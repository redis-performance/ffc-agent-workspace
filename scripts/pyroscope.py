#!/usr/bin/env python3
"""Push sampling profiles to a Grafana Pyroscope server and read them back.

    scripts/pyroscope.py status
    scripts/pyroscope.py fold perf.script > profile.folded          # `perf script` text -> folded stacks
    scripts/pyroscope.py push profile.folded --sample-rate 999 \\
        --label experiment=EXP-012 --label variant=baseline --label git=<sha> ...
    scripts/pyroscope.py push perf.script --perf-script --sample-rate 999 --label ...   # one series per thread
    scripts/pyroscope.py labels [NAME] [--where k=v,...]
    scripts/pyroscope.py top  'experiment=EXP-012,variant=baseline'
    scripts/pyroscope.py diff 'experiment=EXP-012,variant=baseline' 'experiment=EXP-012,variant=candidate'
    scripts/pyroscope.py top-file profile.folded                    # no server needed
    scripts/pyroscope.py diff-file a.folded b.folded                # no server needed

The server is never named in this repository. Settings come from the environment, then from the
private file that scripts/mcp-serve.sh also reads (KEY=VALUE lines, mode 0600):

    PYROSCOPE_URL          base URL, e.g. http://127.0.0.1:4040 (not needed with PYROSCOPE_SSM_TARGET)
    PYROSCOPE_TENANT       tenant, sent as X-Scope-OrgID (default: this workspace's own, below)
    PYROSCOPE_USER / PYROSCOPE_PASSWORD   optional HTTP basic auth
    PYROSCOPE_SSM_TARGET   optional EC2 instance id: reach port 4040 through an AWS SSM port-forward
    PYROSCOPE_AWS_PROFILE / PYROSCOPE_AWS_REGION   for that port-forward
    PYROSCOPE_SERVICE      service name of the series (default below)

A sampling profile says where the cycles went. It is not a timing result and it is not TMA.
Push after the timed runs, never during them. See docs/PYROSCOPE.md.
"""
from __future__ import annotations

import argparse
import base64
import collections
import contextlib
import hashlib
import http.client
import json
import os
import re
import socket
import stat
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request

DEFAULT_SERVICE = 'ffc-bench'
DEFAULT_TENANT = 'ffc'   # one tenant per workspace, so workspaces never mix or see each other's data
PROFILE_TYPE = 'process_cpu:cpu:nanoseconds:cpu:nanoseconds'
MAX_LINES = 8000        # default tenant limits drop a whole profile above ~16k samples or 4 MiB,
MAX_BYTES = 1 << 20     # so a push goes out in paced chunks
MAX_RANGE_MS = 31 * 86400 * 1000 - 60000
LABEL_NAME = re.compile(r'^[A-Za-z_][A-Za-z0-9_]*$')
RESERVED = ('service_name', '__name__')
HEADER = re.compile(r'^\s*(\S.*?)\s+\d+(?:/\d+)?\s+(?:\[\d+\]\s+)?\d+\.\d+:\s')
DSO = r'\([^()]*(?:\(deleted\))?\)'   # "(/path/to/binary)", also "(/path/to/binary (deleted))"
ROOTS = frozenset(('_start', '__libc_start_main', '__libc_start_main_impl', '__libc_start_call_main', 'main',
                   'thread_start', 'start_thread', 'clone', 'clone3', '__clone', '__clone3', '[unknown]'))


class Unconfigured(RuntimeError):
    pass


# ---------------------------------------------------------------- settings

def env_file():
    base = os.environ.get('XDG_CONFIG_HOME') or os.path.expanduser('~/.config')
    return os.environ.get('PERF_WORKSPACE_ENV') or os.path.join(base, 'perf-agent-workspace', 'mcp.env')


_env_loaded = False


def load_env():
    """Fill unset PYROSCOPE_* variables from the private file, once. The environment wins."""
    global _env_loaded
    if _env_loaded:
        return
    path = env_file()
    if os.path.isfile(path):
        if stat.S_IMODE(os.stat(path).st_mode) & 0o077:
            raise RuntimeError('%s must be mode 0600' % path)
        with open(path) as f:
            for line in f:
                m = re.match(r'^([A-Za-z_][A-Za-z0-9_]*)=(.*)$', line.strip())
                if m and m.group(1).startswith('PYROSCOPE_') and not os.environ.get(m.group(1)):
                    value = m.group(2)
                    if len(value) >= 2 and value[0] == value[-1] and value[0] in '"\'':
                        value = value[1:-1]
                    os.environ[m.group(1)] = value
    _env_loaded = True


def setting(name, default=''):
    load_env()
    return os.environ.get(name) or default


def service():
    return setting('PYROSCOPE_SERVICE', DEFAULT_SERVICE)


def tenant():
    return setting('PYROSCOPE_TENANT', DEFAULT_TENANT)


def configured():
    return bool(setting('PYROSCOPE_URL') or setting('PYROSCOPE_SSM_TARGET'))


def free_port():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


@contextlib.contextmanager
def server():
    """Yield the base URL, opening an SSM port-forward for the duration when one is configured."""
    load_env()
    url, target = setting('PYROSCOPE_URL'), setting('PYROSCOPE_SSM_TARGET')
    if url:
        yield url.rstrip('/')
        return
    if not target:
        raise Unconfigured('Pyroscope is not configured: set PYROSCOPE_URL (or PYROSCOPE_SSM_TARGET) in the '
                           'environment or in %s. See docs/PYROSCOPE.md.' % env_file())
    port = free_port()
    cmd = ['aws', 'ssm', 'start-session', '--target', target,
           '--document-name', 'AWS-StartPortForwardingSession',
           '--parameters', 'portNumber=4040,localPortNumber=%d' % port]
    if setting('PYROSCOPE_AWS_PROFILE'):
        cmd += ['--profile', setting('PYROSCOPE_AWS_PROFILE')]
    if setting('PYROSCOPE_AWS_REGION'):
        cmd += ['--region', setting('PYROSCOPE_AWS_REGION')]
    log = tempfile.TemporaryFile()   # a file, not a pipe: nothing reads it while the session is open
    try:
        proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                                start_new_session=True)
    except OSError as e:
        log.close()
        raise RuntimeError('cannot start the AWS CLI for the SSM port-forward: %s' % e) from None
    try:
        deadline = time.time() + 30
        while True:
            if proc.poll() is not None:
                log.seek(0)
                out = log.read().decode(errors='replace')[-400:]
                raise RuntimeError('the SSM port-forward ended (is the AWS login current?): %s' % out.strip())
            try:
                socket.create_connection(('127.0.0.1', port), timeout=1).close()
                break
            except OSError:
                if time.time() > deadline:
                    raise RuntimeError('the SSM port-forward did not open within 30 s') from None
                time.sleep(0.3)
        yield 'http://127.0.0.1:%d' % port
    finally:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(proc.pid, 15)
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            with contextlib.suppress(ProcessLookupError):
                os.killpg(proc.pid, 9)
            proc.wait()
        log.close()


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """A redirect would carry the credentials and the tenant to a host that was not configured."""

    def redirect_request(self, *args, **kwargs):
        return None


LOOPBACK = ('127.0.0.1', 'localhost', '::1')
OPENER = urllib.request.build_opener(NoRedirect)
# This machine (which includes the SSM port-forward) is never reached through an http_proxy.
LOCAL_OPENER = urllib.request.build_opener(NoRedirect, urllib.request.ProxyHandler({}))


def opener(base):
    return LOCAL_OPENER if urllib.parse.urlsplit(base).hostname in LOOPBACK else OPENER


def auth_headers(base):
    headers = {'X-Scope-OrgID': tenant()}
    if setting('PYROSCOPE_USER'):
        u = urllib.parse.urlsplit(base)
        if u.scheme != 'https' and u.hostname not in LOOPBACK:
            raise RuntimeError('refusing to send PYROSCOPE_USER/PYROSCOPE_PASSWORD over plain http to a '
                               'host that is not this machine: use an https URL')
        token = '%s:%s' % (setting('PYROSCOPE_USER'), setting('PYROSCOPE_PASSWORD'))
        headers['Authorization'] = 'Basic ' + base64.b64encode(token.encode()).decode()
    return headers


def request(base, path, body=None, data=None, params=None, retries=4):
    url = base + path + ('?' + urllib.parse.urlencode(params) if params else '')
    headers = auth_headers(base)
    if body is not None:
        data = json.dumps(body).encode()
        headers['Content-Type'] = 'application/json'
    for attempt in range(retries + 1):
        req = urllib.request.Request(url, data=data, headers=headers, method='POST')
        try:
            with opener(base).open(req, timeout=120) as r:
                raw = r.read()
                return json.loads(raw) if raw.strip().startswith(b'{') else raw.decode(errors='replace')
        except urllib.error.HTTPError as e:
            msg = e.read().decode(errors='replace')[:500]
            if e.code in (429, 500, 502, 503, 504) and attempt < retries:
                time.sleep(2 ** attempt)
                continue
            raise RuntimeError('HTTP %d from %s: %s' % (e.code, path, msg)) from None
        except urllib.error.URLError as e:
            if attempt < retries:
                time.sleep(2 ** attempt)
                continue
            raise RuntimeError('cannot reach the Pyroscope server: %s' % e.reason) from None
        except (OSError, http.client.HTTPException) as e:   # a timeout, or an answer that is not HTTP
            raise RuntimeError('the Pyroscope server did not answer: %s' % (e or type(e).__name__)) from None


def check_ready(base):
    """Refuse to push to a server that says it is not ready: it can answer 200 and still drop the data."""
    req = urllib.request.Request(base + '/ready', headers=auth_headers(base))
    try:
        with opener(base).open(req, timeout=15) as r:
            body = r.read().decode(errors='replace').strip()
    except urllib.error.HTTPError as e:
        if e.code == 503:
            raise RuntimeError('the Pyroscope server is not ready yet: %s'
                               % e.read().decode(errors='replace').strip()[:200]) from None
        if e.code in (401, 403):
            raise RuntimeError('the Pyroscope server refused the request (HTTP %d): %s' % (
                e.code, 'check PYROSCOPE_USER and PYROSCOPE_PASSWORD' if setting('PYROSCOPE_USER')
                else 'it wants credentials and PYROSCOPE_USER is not set')) from None
        if 300 <= e.code < 400:
            raise RuntimeError('the Pyroscope server answered /ready with a redirect (HTTP %d), which is '
                               'not followed: set PYROSCOPE_URL to the final address' % e.code) from None
        return  # the endpoint is not exposed on this path: readiness unknown
    except (OSError, http.client.HTTPException):
        return
    if body != 'ready':
        raise RuntimeError('the Pyroscope server is not ready yet: %s' % body[:200])


# ---------------------------------------------------------------- labels and selectors

def clean(value, n=96):
    return re.sub(r'[^A-Za-z0-9_.:/+-]+', '_', str(value)).strip('_')[:n] or 'none'


def parse_labels(items):
    labels = {}
    for item in items or []:
        key, sep, value = item.partition('=')
        if not sep or not LABEL_NAME.match(key) or key in RESERVED:
            raise ValueError('bad label %r (want name=value)' % item)
        labels[key] = clean(value)
    return labels


def selector(text):
    parts = ['service_name="%s"' % service()]
    for item in filter(None, (t.strip() for t in (text or '').split(','))):
        m = re.match(r'^([A-Za-z_][A-Za-z0-9_]*)\s*(=~|!=|!~|=)\s*(.*)$', item)
        if not m:
            raise ValueError('bad matcher %r (want k=v or k=~regex)' % item)
        parts.append('%s%s"%s"' % (m.group(1), m.group(2), m.group(3).replace('\\', '\\\\').replace('"', '\\"')))
    return '{%s}' % ','.join(parts)


def ranged(base, path, make_body, days):
    """POST a querier call over the last `days`, shrinking once to the server's max_query_length."""
    end = int(time.time() * 1000)
    start = max(end - min(int(days * 86400000), MAX_RANGE_MS), 0)
    try:
        return request(base, path, body=make_body(start, end))
    except RuntimeError as e:
        m = re.search(r'max_query_length.*limit: (\d+)([dhm])', str(e))
        if not m:
            raise
        limit = int(m.group(1)) * {'d': 86400000, 'h': 3600000, 'm': 60000}[m.group(2)] - 60000
        return request(base, path, body=make_body(end - limit, end))


# ---------------------------------------------------------------- folding

def fold_perf_script(lines):
    """`perf script` text -> {thread name: Counter of 'root;...;leaf'}.

    Each sample counts once (the period is ignored). The thread name is perf's `comm`.
    """
    stacks, frames, comm = collections.defaultdict(collections.Counter), [], None

    def flush():
        nonlocal frames, comm
        if comm is not None:
            stacks[comm][';'.join(reversed(frames)) if frames else '[unknown]'] += 1
        frames, comm = [], None

    for line in lines:
        if not line.strip():
            flush()
            continue
        # A sample header is "comm pid[/tid] [cpu] seconds.micros: ..."; perf pads the comm with
        # leading blanks when there is no call graph, so indentation does not tell the two apart.
        head = HEADER.match(line)
        if head or not line[0].isspace():
            flush()
            if not head:   # no time field (a custom `perf script -F`): comm is what precedes the pid
                head = re.match(r'^(.*?)\s+\d+(?:/\d+)?\s', line)
            comm = head.group(1).strip() if head else 'unknown'
            # Flat captures (no call graph) carry the symbol on the header line.
            flat = re.match(r'^.*:\s+[0-9a-f]+\s+(.+?)\s+' + DSO + r'\s*$', line)
            if flat:
                frames = [re.sub(r'\+0x[0-9a-f]+$', '', flat.group(1))]
            continue
        m = re.match(r'^\s+[0-9a-f]+\s+(.+?)\s+' + DSO + r'\s*$', line)
        if m:
            frames.append(re.sub(r'\+0x[0-9a-f]+$', '', m.group(1)))
    flush()
    return stacks


def read_folded(path):
    with open(path) as f:
        return [line for line in f if line.strip()]


def chunks(lines):
    out, size = [], 0
    for line in lines:
        if out and (len(out) >= MAX_LINES or size + len(line) > MAX_BYTES):
            yield out
            out, size = [], 0
        out.append(line)
        size += len(line)
    if out:
        yield out


# ---------------------------------------------------------------- aggregation

def aggregate_folded(lines):
    self_, total, roots, grand, depth = collections.Counter(), collections.Counter(), collections.Counter(), 0, 0
    for line in lines:
        stack, _, n = line.strip().rpartition(' ')
        n = int(n)
        frames = stack.split(';')
        grand += n
        self_[frames[-1]] += n
        roots[frames[0]] += n
        depth = max(depth, len(frames))
        for name in set(frames):
            total[name] += n
    return {'self': self_, 'total': total, 'grand': grand, 'roots': roots, 'depth': depth}


def aggregate_flamegraph(fg):
    """Per-function self and total from the querier's flame graph (levels of x-delta, width, self, name)."""
    names = fg.get('names', [])
    self_, total, roots = collections.Counter(), collections.Counter(), collections.Counter()
    prev = []
    levels = fg.get('levels', [])
    for depth, level in enumerate(levels):
        vals = [int(v) for v in level.get('values', [])]
        cur, x, pi = [], 0, 0
        for j in range(0, len(vals) - 3, 4):
            x += vals[j]
            width, own, name = vals[j + 1], vals[j + 2], names[vals[j + 3]]
            while pi + 1 < len(prev) and prev[pi][0] + prev[pi][1] <= x:
                pi += 1
            parent = prev[pi] if prev and prev[pi][0] <= x < prev[pi][0] + prev[pi][1] else None
            node = (x, width, name, parent)
            cur.append(node)
            x += width
            if depth == 0 and name == 'total':
                continue
            self_[name] += own
            if depth == 1:
                roots[name] += width
            anc, recursive = parent, False
            while anc is not None:
                if anc[2] == name:
                    recursive = True
                    break
                anc = anc[3]
            if not recursive:
                total[name] += width
        prev = cur
    return {'self': self_, 'total': total, 'grand': int(fg.get('total', 0) or sum(self_.values())),
            'roots': roots, 'depth': max(len(levels) - 1, 0)}


def top_rows(agg, n):
    grand = agg['grand'] or 1
    return [{'function': name, 'self_pct': round(100.0 * own / grand, 2),
             'total_pct': round(100.0 * agg['total'][name] / grand, 2)}
            for name, own in agg['self'].most_common(n)]


def diff_rows(a, b, n):
    for side, agg in (('a', a), ('b', b)):
        if not agg['grand']:
            raise RuntimeError('side %s has no samples (check the labels): nothing to compare' % side)
    ga, gb = a['grand'], b['grand']
    rows = []
    for name in set(a['self']) | set(b['self']):
        pa, pb = 100.0 * a['self'][name] / ga, 100.0 * b['self'][name] / gb
        rows.append({'function': name, 'a_self_pct': round(pa, 2), 'b_self_pct': round(pb, 2),
                     'delta_pp': round(pb - pa, 2)})
    rows.sort(key=lambda r: -abs(r['delta_pp']))
    return rows[:n]


def unrooted(agg):
    """Share of samples whose stack was cut short (its root is not a program or thread entry)."""
    if not agg['grand'] or agg['depth'] < 2:
        return None
    cut = sum(n for r, n in agg['roots'].items() if r not in ROOTS)
    return round(100.0 * cut / agg['grand'], 1)


# ---------------------------------------------------------------- operations (also used by the MCP server)

def op_status():
    load_env()
    out = {'configured': configured(), 'service': service(), 'tenant': tenant(),
           'transport': 'url' if setting('PYROSCOPE_URL') else 'ssm' if setting('PYROSCOPE_SSM_TARGET') else None}
    if out['configured']:
        try:
            with server() as base:
                r = ranged(base, '/querier.v1.QuerierService/LabelNames',
                           lambda s, e: {'start': s, 'end': e, 'matchers': [selector('')]}, 7)
            out['reachable'] = True
            out['label_names'] = r.get('names', []) if isinstance(r, dict) else []
        except RuntimeError as e:
            out['reachable'] = False
            out['error'] = str(e)
    return out


def op_labels(name=None, where='', days=30):
    with server() as base:
        if name:
            r = ranged(base, '/querier.v1.QuerierService/LabelValues',
                       lambda s, e: {'name': name, 'start': s, 'end': e, 'matchers': [selector(where)]}, days)
        else:
            r = ranged(base, '/querier.v1.QuerierService/LabelNames',
                       lambda s, e: {'start': s, 'end': e, 'matchers': [selector(where)]}, days)
    return r.get('names', []) if isinstance(r, dict) else []


def merged(base, sel, days):
    r = ranged(base, '/querier.v1.QuerierService/SelectMergeStacktraces',
               lambda s, e: {'profileTypeID': PROFILE_TYPE, 'labelSelector': selector(sel), 'start': s, 'end': e,
                             'maxNodes': 16384}, days)
    return aggregate_flamegraph(r.get('flamegraph', {}) if isinstance(r, dict) else {})


def op_top(sel, n=25, days=30):
    with server() as base:
        agg = merged(base, sel, days)
    return {'selector': selector(sel), 'total_ns': agg['grand'], 'unrooted_pct': unrooted(agg),
            'rows': top_rows(agg, n)}


def op_diff(a, b, n=25, days=30):
    with server() as base:
        sides = [merged(base, s, days) for s in (a, b)]
    return {'a': selector(a), 'b': selector(b), 'a_total_ns': sides[0]['grand'], 'b_total_ns': sides[1]['grand'],
            'rows': diff_rows(sides[0], sides[1], n)}


def op_push(path, sample_rate, labels, dry_run=False, perf_script=False, min_share=1.0):
    """Push one folded file, or one series per thread (label `comm`) from `perf script` text.

    Threads under `min_share` percent of the samples (the launcher before exec, e.g. taskset) are
    not pushed; they are listed as skipped.
    """
    if sample_rate <= 0:
        raise ValueError('--sample-rate must be the positive sampling frequency of the capture, in Hz')
    if perf_script:
        with open(path) as f:
            by_comm = fold_perf_script(f)
        grand = sum(sum(stacks.values()) for stacks in by_comm.values())
        if not grand:
            raise RuntimeError('%s has no samples' % path)
        if all(100.0 * sum(stacks.values()) / grand < min_share for stacks in by_comm.values()):
            raise RuntimeError('every thread in %s is under %.1f%% of the samples: lower --min-share' % (path, min_share))
        out = []
        for comm, stacks in sorted(by_comm.items()):
            n = sum(stacks.values())
            if 100.0 * n / grand < min_share:
                out.append({'file': path, 'comm': comm, 'samples': n, 'pushed': False,
                            'skipped': 'under %.1f%% of the samples' % min_share})
                continue
            out.append(push_lines(path, ['%s %d\n' % kv for kv in sorted(stacks.items())], sample_rate,
                                  dict(labels, comm=clean(comm)), dry_run))
        return out
    return push_lines(path, read_folded(path), sample_rate, labels, dry_run)


def push_lines(path, lines, sample_rate, labels, dry_run):
    samples = sum(int(line.rsplit(' ', 1)[1]) for line in lines)
    if not samples:
        raise RuntimeError('%s has no samples' % path)
    name = '%s.cpu{%s}' % (service(), ','.join('%s=%s' % kv for kv in sorted(labels.items())))
    parts = list(chunks(lines))
    record = {'file': path, 'series': name, 'samples': samples, 'stacks': len(lines), 'chunks': len(parts),
              'sample_rate': sample_rate, 'seconds': round(samples / sample_rate, 2),
              'content_sha256': hashlib.sha256(''.join(lines).encode()).hexdigest()}
    if dry_run:
        return dict(record, pushed=False)
    with server() as base:
        check_ready(base)
        # Stamped at push time: servers refuse samples older than their ingestion window.
        until = int(time.time())
        since = until - max(int(round(samples / sample_rate)), 1)
        for part in parts:
            request(base, '/ingest', data=''.join(part).encode(), params={
                'name': name, 'from': since, 'until': until, 'format': 'folded',
                'sampleRate': sample_rate, 'spyName': 'perf_script'})
            time.sleep(0.5)
    return dict(record, pushed=True, tenant=tenant(),
                pushed_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()))


# ---------------------------------------------------------------- command line

def table(rows, columns):
    if not rows:
        print('(no samples)')
        return
    widths = [max(len(c), *(len(str(r[c])) for r in rows)) for c in columns]
    for row in [dict(zip(columns, columns))] + rows:
        print('  '.join(str(row[c]).rjust(w) if c != 'function' else str(row[c]).ljust(w)
                        for c, w in zip(columns, widths)).rstrip())


def main():
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('--json', action='store_true', help='print JSON (goes before the command)')
    sub = p.add_subparsers(dest='cmd', required=True)
    sub.add_parser('status')
    s = sub.add_parser('fold')
    s.add_argument('file', nargs='?', help='`perf script` text (default stdin)')
    s.add_argument('--comm', help='keep one thread name only (default: all threads together)')
    s = sub.add_parser('push')
    s.add_argument('file')
    s.add_argument('--sample-rate', type=int, required=True)
    s.add_argument('--label', action='append', default=[])
    s.add_argument('--dry-run', action='store_true')
    s.add_argument('--perf-script', action='store_true',
                   help='FILE is `perf script` text: push one series per thread, labelled comm=<thread name>')
    s.add_argument('--min-share', type=float, default=1.0,
                   help='with --perf-script: skip threads under this percent of the samples (default 1)')
    s = sub.add_parser('labels')
    s.add_argument('name', nargs='?')
    s.add_argument('--where', default='')
    s.add_argument('--days', type=float, default=30)
    for cmd in ('top', 'diff'):
        s = sub.add_parser(cmd)
        s.add_argument('a')
        if cmd == 'diff':
            s.add_argument('b')
        s.add_argument('-n', type=int, default=25)
        s.add_argument('--days', type=float, default=30)
    for cmd in ('top-file', 'diff-file'):
        s = sub.add_parser(cmd)
        s.add_argument('a')
        if cmd == 'diff-file':
            s.add_argument('b')
        s.add_argument('-n', type=int, default=25)
    a = p.parse_args()

    try:
        if a.cmd == 'fold':
            src = open(a.file) if a.file else sys.stdin
            merged_stacks = collections.Counter()
            for comm, stacks in fold_perf_script(src).items():
                if a.comm in (None, comm):
                    merged_stacks.update(stacks)
            for stack, n in sorted(merged_stacks.items()):
                print('%s %d' % (stack, n))
            return
        if a.cmd == 'status':
            out = op_status()
        elif a.cmd == 'push':
            out = op_push(a.file, a.sample_rate, parse_labels(a.label), a.dry_run, a.perf_script, a.min_share)
        elif a.cmd == 'labels':
            out = op_labels(a.name, a.where, a.days)
        elif a.cmd == 'top':
            out = op_top(a.a, a.n, a.days)
        elif a.cmd == 'diff':
            out = op_diff(a.a, a.b, a.n, a.days)
        elif a.cmd == 'top-file':
            agg = aggregate_folded(read_folded(a.a))
            out = {'file': a.a, 'samples': agg['grand'], 'unrooted_pct': unrooted(agg), 'rows': top_rows(agg, a.n)}
        else:
            sides = [aggregate_folded(read_folded(f)) for f in (a.a, a.b)]
            out = {'a': a.a, 'b': a.b, 'rows': diff_rows(sides[0], sides[1], a.n)}
    except (RuntimeError, ValueError, OSError) as e:
        sys.exit('pyroscope: %s' % e)

    if a.json or a.cmd in ('status', 'push'):
        print(json.dumps(out, indent=2))
    elif a.cmd == 'labels':
        print('\n'.join(out))
    elif a.cmd in ('top', 'top-file'):
        table(out['rows'], ['self_pct', 'total_pct', 'function'])
        if out['unrooted_pct'] is not None:
            print('unrooted_pct: %s' % out['unrooted_pct'])
    else:
        table(out['rows'], ['a_self_pct', 'b_self_pct', 'delta_pp', 'function'])


if __name__ == '__main__':
    main()
