#!/usr/bin/env -S uv run --quiet --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["mcp[cli]>=1.24,<2"]
# ///
"""Push TMA runs to the shared topdown server and read them back.

    scripts/topdown_shared.py status
    scripts/topdown_shared.py push RUN_ID [--db PATH]      # a run collected here, by `topdown collect`
    scripts/topdown_shared.py push-file run.json           # a document written by `topdown export`
    scripts/topdown_shared.py tools
    scripts/topdown_shared.py call TOOL '{"json": "arguments"}'
    scripts/topdown_shared.py serve                        # MCP server over stdio (scripts/mcp-serve.sh topdown-shared)

The shared server holds runs pushed from many machines, so they can be listed, queried and compared in
one place. It never collects: collect locally with the `topdown` server or CLI, then push the run.

The server is never named in this repository. Settings come from the environment, then from the private
file that scripts/mcp-serve.sh also reads (KEY=VALUE lines, mode 0600):

    TOPDOWN_SHARED_URL        the MCP endpoint, https://<host>/mcp
    TOPDOWN_SHARED_USER / TOPDOWN_SHARED_PASSWORD   HTTP basic auth; the user decides the tenant label
    TOPDOWN_SHARED_FFC_USER / TOPDOWN_SHARED_FFC_PASSWORD   the same for this workspace only; they win,
                              so one private file can serve several workspaces

Without them nothing is sent anywhere, and every command says "not configured".
A TMA classification is not a timing result. Collect after the timed runs, never during them.
"""
from __future__ import annotations

import argparse
import asyncio
import base64
import json
import os
import re
import stat
import subprocess
import sys
import urllib.parse

TOPDOWN_VERSION = os.environ.get('TOPDOWN_VERSION', '0.3.3')
LOOPBACK = ('127.0.0.1', 'localhost', '::1')
STATUS_TOOL = 'topdown_shared_status'
WORKSPACE = 'ffc'   # this workspace's tenant on the shared server


class Unconfigured(RuntimeError):
    pass


# ---------------------------------------------------------------- settings

def env_file():
    base = os.environ.get('XDG_CONFIG_HOME') or os.path.expanduser('~/.config')
    return os.environ.get('PERF_WORKSPACE_ENV') or os.path.join(base, 'perf-agent-workspace', 'mcp.env')


_env_loaded = False


def load_env():
    """Fill unset TOPDOWN_SHARED_* variables from the private file, once. The environment wins."""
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
                if m and m.group(1).startswith('TOPDOWN_SHARED_') and not os.environ.get(m.group(1)):
                    value = m.group(2)
                    if len(value) >= 2 and value[0] == value[-1] and value[0] in '"\'':
                        value = value[1:-1]
                    os.environ[m.group(1)] = value
    _env_loaded = True


def setting(name):
    load_env()
    return os.environ.get(name) or ''


def credentials():
    own = 'TOPDOWN_SHARED_%s_' % WORKSPACE.upper()
    if setting(own + 'USER'):
        return setting(own + 'USER'), setting(own + 'PASSWORD')
    return setting('TOPDOWN_SHARED_USER'), setting('TOPDOWN_SHARED_PASSWORD')


def endpoint():
    """The endpoint URL and the request headers, or Unconfigured."""
    url, (user, password) = setting('TOPDOWN_SHARED_URL'), credentials()
    if not url:
        raise Unconfigured('The shared topdown server is not configured: set TOPDOWN_SHARED_URL, TOPDOWN_SHARED_USER '
                           'and TOPDOWN_SHARED_PASSWORD in the environment or in %s. It is optional: without access, '
                           'keep the run local and record "not pushed" with the reason. See docs/TOPDOWN-SHARED.md.'
                           % env_file())
    u = urllib.parse.urlsplit(url)
    if u.scheme not in ('http', 'https') or not u.hostname or u.username or u.password:
        raise RuntimeError('TOPDOWN_SHARED_URL must be an http(s) URL without credentials in it')
    headers = {}
    if user:
        if u.scheme != 'https' and u.hostname not in LOOPBACK:
            raise RuntimeError('refusing to send TOPDOWN_SHARED_USER/TOPDOWN_SHARED_PASSWORD over plain http to a '
                               'host that is not this machine: use an https URL')
        headers['Authorization'] = 'Basic ' + base64.b64encode(('%s:%s' % (user, password)).encode()).decode()
    return url, headers


# ---------------------------------------------------------------- the remote server

def describe(error):
    """A short reason for a failed call; an exception group is reduced to its first cause."""
    while getattr(error, 'exceptions', None):
        error = error.exceptions[0]
    status = getattr(getattr(error, 'response', None), 'status_code', None)
    if status == 401:
        return 'the server refused the credentials (HTTP 401): check the TOPDOWN_SHARED user and password'
    if status == 413:
        return 'the run is too large for one request (HTTP 413): collect at a lower level or for a shorter time'
    if status in (502, 503):
        return 'the server is up but its topdown service is not (HTTP %d): tell whoever runs it' % status
    if status:
        return 'the server answered HTTP %d' % status
    return '%s: %s' % (type(error).__name__, str(error)[:200] or 'no detail')


async def with_session(action):
    """Run `action(session)` against the shared server in one MCP session."""
    import httpx
    from mcp import ClientSession
    from mcp.client.streamable_http import streamablehttp_client

    url, headers = endpoint()

    def client(headers=None, timeout=None, auth=None):
        # No redirects: one would carry the credentials to a host that was not configured.
        return httpx.AsyncClient(headers=headers, timeout=timeout, auth=auth, follow_redirects=False,
                                 trust_env=urllib.parse.urlsplit(url).hostname not in LOOPBACK)

    try:
        async with streamablehttp_client(url, headers=headers, httpx_client_factory=client) as (read, write, _):
            async with ClientSession(read, write) as session:
                await session.initialize()
                return await action(session)
    except Unconfigured:
        raise
    except BaseException as e:  # the SDK raises exception groups from its task group
        if isinstance(e, (KeyboardInterrupt, SystemExit)):
            raise
        raise RuntimeError('cannot use the shared topdown server: %s' % describe(e)) from None


def text_of(result):
    return '\n'.join(c.text for c in result.content if getattr(c, 'type', '') == 'text')


async def remote_tools():
    return (await with_session(lambda s: s.list_tools())).tools


async def remote_call(name, arguments):
    return await with_session(lambda s: s.call_tool(name, arguments))


# ---------------------------------------------------------------- operations

async def op_status():
    out = {'configured': bool(setting('TOPDOWN_SHARED_URL')), 'user': credentials()[0] or None}
    if out['configured']:
        try:
            out['tools'] = [t.name for t in await remote_tools()]
            out['reachable'] = True
        except RuntimeError as e:
            out['reachable'] = False
            out['error'] = str(e)
    return out


def export_local(run_id, db=None):
    """The run as a document, from the local store, through the pinned topdown CLI."""
    if not re.fullmatch(r'[A-Za-z0-9_.:-]{1,128}', run_id):
        raise ValueError('bad run id')
    cmd = ['uvx', '--quiet', '--from', 'topdown-profiler==%s' % TOPDOWN_VERSION, 'topdown', 'export', '--run-id', run_id]
    if db:
        cmd += ['--db', db]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise RuntimeError('cannot run the topdown CLI: %s' % e) from None
    if p.returncode:
        raise RuntimeError('topdown export failed: %s' % (p.stderr.strip() or p.stdout.strip())[-300:])
    return json.loads(p.stdout)


async def op_push(document):
    if not isinstance(document, dict) or document.get('format') != 'topdown-run':
        raise ValueError('not a topdown-run document (write one with `topdown export`)')
    result = await remote_call('import_topdown_run', {'run': document})
    body = text_of(result)
    if result.isError:
        raise RuntimeError('the server refused the run: %s' % body[:500])
    try:
        return json.loads(body)
    except ValueError:
        return {'result': body}


# ---------------------------------------------------------------- MCP server over stdio

async def serve():
    """Offer the shared server's tools over stdio. Unconfigured, it offers one tool that says so."""
    import mcp.types as types
    from mcp.server.lowlevel import Server
    from mcp.server.stdio import stdio_server

    server = Server('topdown-shared')
    status_tool = types.Tool(
        name=STATUS_TOOL,
        description='Whether the shared topdown server is configured and reachable, and which user (tenant) is used. '
                    'It holds runs pushed from many machines; it never collects. Collect with the local topdown '
                    'server, then push the run with import_topdown_run (pass the document from export_topdown_run).',
        inputSchema={'type': 'object', 'properties': {}})

    @server.list_tools()
    async def list_tools():
        try:
            return [status_tool] + [t for t in await remote_tools() if t.name != STATUS_TOOL]
        except RuntimeError:
            return [status_tool]

    @server.call_tool()
    async def call_tool(name, arguments):
        try:
            if name == STATUS_TOOL:
                return [types.TextContent(type='text', text=json.dumps(await op_status(), indent=2))]
            return await remote_call(name, arguments or {})
        except (RuntimeError, ValueError) as e:
            return types.CallToolResult(content=[types.TextContent(type='text', text=str(e))], isError=True)

    async with stdio_server() as (read, write):
        await server.run(read, write, server.create_initialization_options())


# ---------------------------------------------------------------- command line

def main():
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = p.add_subparsers(dest='cmd', required=True)
    sub.add_parser('status')
    s = sub.add_parser('push')
    s.add_argument('run_id')
    s.add_argument('--db', help='local topdown database (default: the topdown default)')
    s = sub.add_parser('push-file')
    s.add_argument('file', help="a document written by `topdown export`; '-' reads stdin")
    sub.add_parser('tools')
    s = sub.add_parser('call')
    s.add_argument('tool')
    s.add_argument('arguments', nargs='?', default='{}', help='JSON object')
    sub.add_parser('serve')
    a = p.parse_args()

    try:
        if a.cmd == 'serve':
            asyncio.run(serve())
            return
        if a.cmd == 'status':
            out = asyncio.run(op_status())
        elif a.cmd == 'push':
            endpoint()  # fail before exporting when nothing is configured
            out = asyncio.run(op_push(export_local(a.run_id, a.db)))
        elif a.cmd == 'push-file':
            endpoint()
            with (sys.stdin if a.file == '-' else open(a.file)) as f:
                out = asyncio.run(op_push(json.load(f)))
        elif a.cmd == 'tools':
            for t in asyncio.run(remote_tools()):
                print('%-24s %s' % (t.name, (t.description or '').strip().split('\n')[0]))
            return
        else:
            result = asyncio.run(remote_call(a.tool, json.loads(a.arguments)))
            print(text_of(result))
            sys.exit(1 if result.isError else 0)
    except ImportError as e:
        sys.exit('topdown-shared: the mcp SDK is missing (%s): run this file directly (it starts through uv), '
                 'or with `uv run --with "mcp[cli]>=1.24,<2" python scripts/topdown_shared.py`' % e.name)
    except (RuntimeError, ValueError, OSError) as e:
        sys.exit('topdown-shared: %s' % e)
    print(json.dumps(out, indent=2))


if __name__ == '__main__':
    main()
