# Ballots and aggregate

## Voter 1

1. Proposal 2. It gives the clearest distinction between removing stores from the common path and removing argument setup from the fallback branch, and names the regular and supplemental correctness gates.
2. Proposal 3. It proposes the same implementation and adds a useful check for GCC clones, with less detail about the correctness gate.

Blocking objection: none.

## Voter 2

1. Proposal 1
2. Proposal 3

Blocking objection: none.

Both proposals specify the same source change. Proposal 1 ranks first because its disassembly check explicitly accounts for replacement spills and its benchmark plan names all datasets and control rows. Proposal 3 adds a useful reminder to inspect GCC clones.

## Voter 3

1. Proposal 1
2. Proposal 2

Both propose the same scalar argument change. Proposal 1 ranks first because its disassembly check explicitly accounts for equivalent spills and identifies where to look for independent sampling evidence.

Blocking objections: none.

## Initial aggregate

| Proposal | Median rank | Rank sum | Blocking objection |
|---|---:|---:|---|
| 1 | 1 | 2 | None |
| 2 | 1.5 | 3 | None |
| 3 | 2 | 4 | None |

Proposal 1 agreed outright. Zero revisions.
