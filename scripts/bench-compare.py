#!/usr/bin/env python3
"""Noise floor and baseline-vs-candidate comparison from scripts/run-bench.sh result files.

    scripts/bench-compare.py --aa A1.txt A2.txt [A3.txt ...]
    scripts/bench-compare.py --baseline B1.txt B2.txt ... --candidate C1.txt C2.txt ...

--aa        runs of ONE binary. Prints, per dataset and parser, each run's MB/s, the median
            and the noise floor: (max - min) / median, in percent.
--baseline / --candidate
            prints the medians, the change in percent, the larger of the two groups' own
            spreads as the noise floor, and whether the change is outside it.

A change inside the noise floor is "not distinguishable", whatever its sign. More runs
narrow a median; they do not narrow the floor of the machine.

The canonical rows are the FIRST `fastfloat` row and the `ffc` row of each dataset, as in
scripts/run-bench.sh. Standard library only.
"""
import argparse
import re
import statistics
import sys

ROW = re.compile(r'^(ffc|fastfloat)\s*:\s*([0-9.]+) MB/s')
SECTION = re.compile(r'^===== (.+) =====$')


def read(path):
    """{(dataset, parser): MB/s} for one result file."""
    out, dataset = {}, None
    with open(path) as f:
        for line in f:
            m = SECTION.match(line.strip())
            if m:
                dataset = m.group(1)
                continue
            m = ROW.match(line)
            if m and dataset and (dataset, m.group(1)) not in out:   # first fastfloat row only
                out[(dataset, m.group(1))] = float(m.group(2))
    if not out:
        sys.exit(f'{path}: no benchmark rows found')
    return out


def group(paths):
    """{(dataset, parser): [MB/s per run]} keeping file order."""
    runs = [read(p) for p in paths]
    keys = list(runs[0])
    for path, run in zip(paths, runs):
        missing = [k for k in keys if k not in run]
        if missing:
            sys.exit(f'{path}: missing rows {missing}')
    return {k: [r[k] for r in runs] for k in keys}


def spread(values):
    return (max(values) - min(values)) / statistics.median(values) * 100


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--aa', nargs='+', metavar='FILE')
    ap.add_argument('--baseline', nargs='+', metavar='FILE')
    ap.add_argument('--candidate', nargs='+', metavar='FILE')
    a = ap.parse_args()

    if a.aa and not (a.baseline or a.candidate):
        if len(a.aa) < 2:
            sys.exit('--aa needs at least two runs of the same binary')
        print(f'A/A noise floor, {len(a.aa)} runs of one binary: (max - min) / median')
        print(f'{"dataset":<14} {"parser":<10} {"runs MB/s":<40} {"median":>9} {"floor %":>8}')
        for (dataset, parser), v in group(a.aa).items():
            runs = ' '.join(f'{x:.0f}' for x in v)
            print(f'{dataset:<14} {parser:<10} {runs:<40} {statistics.median(v):>9.1f} {spread(v):>8.1f}')
        return
    if not (a.baseline and a.candidate) or a.aa:
        ap.error('give --aa FILES, or --baseline FILES --candidate FILES')
    if len(a.baseline) < 2 or len(a.candidate) < 2:
        sys.exit('need at least two baseline and two candidate runs, taken alternately')

    base, cand = group(a.baseline), group(a.candidate)
    print(f'baseline {len(a.baseline)} runs, candidate {len(a.candidate)} runs; medians in MB/s')
    print(f'{"dataset":<14} {"parser":<10} {"baseline":>9} {"candidate":>10} {"change %":>9} {"floor %":>8}  verdict')
    for key, b in base.items():
        if key not in cand:
            sys.exit(f'candidate runs have no row for {key}')
        c = cand[key]
        mb, mc = statistics.median(b), statistics.median(c)
        change = (mc - mb) / mb * 100
        floor = max(spread(b), spread(c))
        verdict = 'outside the noise floor' if abs(change) > floor else 'not distinguishable'
        print(f'{key[0]:<14} {key[1]:<10} {mb:>9.1f} {mc:>10.1f} {change:>+9.1f} {floor:>8.1f}  {verdict}')
    print('Only the row of the parser you changed is the result; the other parser is the control.')


if __name__ == '__main__':
    main()
