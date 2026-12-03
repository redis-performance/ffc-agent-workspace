# Experiment summary — ffc and fast_float

One row per numbered experiment. 64 rows: 19 accepted, 43 rejected, 2 parked; the README
carries the same counts. The numbers in the fourth column are each entry's own headline and are
not comparable across rows (different machines, compilers and sessions).

Every experiment here predates the loop in [AGENTS.md](../AGENTS.md) (written 2026-12-03): none
has population records, and none has a TMA classification from topdown-profiler. The statuses
are the ones given at the time, under the looser rule of the time; "Evidence retained" below
says what each accepted experiment can still show. Experiments run in June 2026 without a
number (`experiments/ff-*`, `pr24-merge-validation`) have their own `RESULTS.md` and are not
counted here.

**Parser**: EXP-001 … EXP-048 all target **ffc** (the workspace optimized ffc in
isolation before the race began at EXP-049). From EXP-049 onward, prefix the `Title`
with the parser under test — `[ffc]` or `[fast_float]` — since either may be the
target. The `Target` column below denotes the dataset/arch/compiler focus, not the parser.

| # | Title | Target | Δ MB/s (best dataset) | Status | Date |
|---|-------|--------|-----------------------|--------|------|
| EXP-064 | `[ffc]` revive outline-slow-resolve (ead51af) on post-#24 tip | gcc-x86 | ice-lake -7.0% random/-4.4% canada, cascade-lake-a -6.3/-10.8/-3.5; clang byte-identical flat. #24 flipped the outline from win to loss | **Rejected** | 2026-07-03 |
| EXP-063 | `[fast_float]` Clinger gate reorder: mantissa bound before rounds_to_nearest probe | gcc+clang x86 | solo ice-lake +2.9/+1.4/+1.8 (r/c/m); accepted stacked with EXP-062 (see combo) | **Accepted** | 2026-07-03 |
| EXP-062 | `[fast_float]` ungate 4-digit SWAR follow-up on GCC (drop __clang__ gate) | gcc-x86 | solo: canada +8.5..+16.6%, mesh +5.6..+17.0% across 3 uarchs; **combo w/ EXP-063: ice-lake +2.4/+15.1/+11.6, no gcc regressions — gcc canada cell FLIPS to fast_float on all 3 uarchs**; exhaustive PASS | **Accepted** | 2026-07-03 |
| EXP-061 | `[fast_float]` exponent-digit loop do-while (ideation proposal #3) | gcc-x86 | ice-lake/cascade-lake-a gcc -1.5..-2.3% consistent, clang neutral; ideation's local +11.5% was scratch-harness layout luck | **Rejected** | 2026-07-03 |
| EXP-060 | `[ffc]` `noinline`+`cold` on `ffc_digit_comp` (the EXP-059 lever applied to ffc) | ffc, x86 | mesh −6% to −19%, canada −1% to −3% on four Intel generations (ffc-only microbench) | **Rejected** | 2026-06-03 |
| EXP-059 | `[fast_float]` marshaling elision + **noinline cold slow-path** (Lemire #384 direction) | fast_float, ARM+Intel | **ARM gcc +75/+73/+196% (random/canada/mesh)**, clang +8/+8/+11%; Ice Lake +19/+17/+17%, Cascade Lake gcc +18/+18/+22% clang +13/+23/+17% (GNR/EMR +16-22% alignment-confounded). Full exhaustive PASS; 4-subagent adversarial review HIGH confidence, 0 must-fix; ARM instr↓ IPC↑. The breakthrough — marshaling IS portable-source-recoverable | **Accepted** (not proposed upstream at the time; later upstreamed as fast_float #386, which was closed in favour of the maintainer's #387) | 2026-06-02 |
| EXP-058 | `[fast_float]` runtime `store_spans` marshaling elision (EXP-057 redux) | fast_float, Intel+ARM | Wins every Intel gen (+8-15%) but regresses ARM Graviton4 (gcc mesh −34%) — over-inlining 3 scanner copies (perf+4-subagent diagnosis). Superseded by EXP-059 | **Parked** (wins on Intel, regresses on ARM) | 2026-06-02 |
| EXP-057 | `[fast_float]` fused no-span fast path (`store_spans` template elision) | fast_float, x86 | clang canada +5.9%/random +3.2% BUT mesh −8.6% clang / −6.1% gcc and gcc regresses all three (drift-controlled, ffc-control flat); two scanner instantiations + re-dispatch icache cost. Reviewer-panel Design A — all 3 designs now closed; marshaling needs PGO not source | **Rejected** | 2026-06-02 |
| EXP-056 | `[fast_float]` combined Clinger exponent range check (port of ffc EXP-012) | fast_float, ARM | GCC canada −25.4% (948→707, codegen cliff); Clang flat | **Rejected** | 2026-06-01 |
| EXP-055 | `[fast_float]` exponent==0 integer fast path (port of ffc EXP-033) | fast_float, ARM | Clang random −3.6% (pre-check branch on hot path; datasets are fractional so exp==0 rarely triggers); no gain | **Rejected** | 2026-06-01 |
| EXP-054 | `[fast_float]` fraction-tail nested-if unroll (port of ffc EXP-015) | fast_float, ARM | GCC random −2.1%, canada −1.5% (residual tail too short after SWAR+4-digit; extra branches cost); Clang canada +1.6% only | **Rejected** | 2026-06-01 |
| EXP-053 | `[fast_float]` 4-digit SWAR follow-up in loop_parse_if_eight_digits (port of ffc EXP-001). Logged as GCC-only; same-session re-validation reversed that and the upstream change (#382) is clang-only, see the correction in the entry | fast_float, ARM | GCC canada +2.6% (948.1 from 924.0, i/f 248.7→229.7), random/mesh flat; Clang excluded (all-compiler version regressed Clang random −6.2%) | **Accepted** | 2026-06-01 |
| EXP-052 | `[fast_float]` 2x unroll of char loop_parse_if_eight_digits (port of ffc EXP-044) | fast_float, ARM | Clang random +2.8% (1365.7 from 1328.8), mesh +1.7%, canada +0.5%; GCC unchanged (#else path) | **Accepted** | 2026-06-01 |
| EXP-051 | `[fast_float]` FASTFLOAT_ASSUME_ROUNDS_TO_NEAREST compile-time macro (port of ffc EXP-030) | fast_float, ARM | GCC canada −2.8% (volatile probe removal cut i/f 248.7→246.2 but raised c/f — GCC used the load to hide latency); Clang +0.8–3.1% marginal; net negative | **Rejected** | 2026-06-01 |
| EXP-050 | `[fast_float]` straight-line nested-if integer-part scan (port of ffc EXP-026/028) | fast_float, ARM | **Corrected (same-session, 2 samples):** canada +3.1%/+2.8% (gcc/clang), mesh +5.4%/+5.1%, random flat. (Originally reported +34% gcc mesh — a stale-baseline artifact; see EXPERIMENTS.md correction.) | **Accepted** | 2026-06-01 |
| EXP-049 | Race setup: fast_float as mutable `redis-performance` fork submodule (live-tracks upstream main), build redirect via `FETCHCONTENT_SOURCE_DIR_FAST_FLOAT`, `test-fast_float.sh` gate, `RACE.md` 12-cell leaderboard, provenance-stamped results | infra (both) | n/a — no algorithm change; establishes the race + dual baselines | **Accepted** | 2026-05-31 |
| EXP-048 | `__attribute__((uninitialized))` on `before`/`frac_end_local` + `has_decimal_point` guard in too_many_digits to eliminate zero-inits at integer-scan merge point | clang-arm | Clang random −1.6% (+5 i/f), canada −2.0% (0 i/f), mesh −2.0% (+1.5 i/f); GCC unchanged — annotation prevents optimization rather than enabling it | **Rejected** | 2026-05-28 |
| EXP-047 | Remove redundant Clang-only `mantissa == 0` guard in exponent=0 fast path | clang-arm | Clang mesh +3.5% (−0.55 i/f); Clang canada −2.2% (binary layout shift moves hot path off cache-line boundary, c/f +2.3% at identical i/f); GCC unchanged | **Rejected** | 2026-05-28 |
| EXP-046 | Split combined sign-check if into dedicated if-negative / else-if-plus branches | clang-arm | Clang canada −1 i/f (+0.4%); Clang mesh −1.9%; GCC mesh −6.4% (+1.35 i/f — constprop.0.isra.0 disrupted) | **Rejected** | 2026-05-28 |
| EXP-045 | Defer `answer.negative` assignment inside sign-check if-block to eliminate `cset` from positive-number path | clang-arm | Clang: −0.7% random/−2.1% canada/−0.2% mesh, i/f +1.00 all (no cset eliminated); GCC mesh −9.2% regression | **Rejected** | 2026-05-28 |
| EXP-044 | Manual 2x unroll of `ffc_loop_parse_if_eight_digits` (while≥16 + if≥8) eliminating loop context for typical inputs | clang-arm | +5.8% random (−22 i/f!), +3.7% canada (−9.7 i/f), +1.1% mesh; GCC unchanged | **Accepted** | 2026-05-27 |
| EXP-043 | Declare SWAR constants as named variables outside loop to trigger Clang LICM hoisting | clang-arm | ≈0% canada/mesh; −2.6% random (alignment regression); 0 i/f reduction — Clang regenerates constants regardless; register pressure structural | **Rejected** | 2026-05-27 |
| EXP-042 | Apply `FFC_DIGIT_ACC10` to exponent parsing accumulator (`exp_number = 10*exp_number + digit`) | clang-arm | +8.9% random, +1.7% mesh, +0.3% canada; GCC unchanged (macro falls through) | **Accepted** | 2026-05-27 |
| EXP-041 | Hoist `ffc_b10_to_b2(q)` before UMULH chain in `ffc_compute_float` to overlap 3-cycle mul with load+UMULH latency | clang-arm, all | Clang −1.9% random, −0.7% canada; GCC −1.0% canada, −2.5% mesh; both schedulers disrupted by extra live register | **Rejected** | 2026-05-27 |
| EXP-040 | SWAR `val*10` shift-add inline asm in `ffc_parse_four_digits_unrolled` and `ffc_parse_eight_digits_unrolled_swar` | clang-arm | −2.1% random, −1.7% canada (OOO hid mul latency; extra instruction pressure regresses); GCC unchanged | **Rejected** | 2026-05-27 |
| EXP-039 | Shift-add inline asm (`add+lsl`) for byte-by-byte digit accumulator (`i*10+d`): 4-cycle Clang mul chain → 2-cycle shift-add chain | clang-arm | +2.2% canada, +1.4% random, +0.4% mesh; GCC unchanged (macro preserves original expression) | **Accepted** | 2026-05-27 |
| EXP-038 | Inline asm `madd` for SWAR accumulator: force fused multiply-add to close 17-cycle recurrence | clang-arm | ≈0% all datasets; `lsr`+`madd` (2 insn) replaces `add-with-barrel-shift` (1 insn); non-SWAR path is real gap | **Rejected** | 2026-05-27 |
| EXP-037 | Do-while loop restructuring in `ffc_loop_parse_if_eight_digits` to hoist accumulator multiply | clang-arm | ≈0% Clang; −3% GCC all datasets; extra inner branch for single-iteration common case | **Rejected** | 2026-05-27 |
| EXP-036 | SWAR `val*10` strength reduction: add+lsl inline asm for Clang/AArch64 | clang-arm | ±0.4% all datasets (noise); 3 muls/iteration downstream absorb the 2-cycle savings; GCC fall-through loop structure is the real gap | **Rejected** | 2026-05-27 |
| EXP-035 | `ffc_acc10` inline asm: Clang/AArch64 smaddl→add+lsl | clang-arm | +2.3% Clang canada; −5.3% GCC canada; smaddl not primary bottleneck; wrapping forces sub onto accumulator critical path for GCC | **Rejected** | 2026-05-27 |
| EXP-034 | Compiler sweep: GCC 13 vs Clang 18 vs GCC `-mcpu=native` on ARM | all | GCC wins: Clang −28% (21% more instructions, lower IPC); `-mcpu=native` ≈ same as `-march=native`; corrected ARM baseline to 1927/1737/1726 MB/s. A measurement sweep, not a code change: "rejected" means no compiler switch was adopted | **Rejected** | 2026-05-27 |
| EXP-033 | Early exit for `exponent == 0` in `ffc_from_chars_advanced` | mesh | +12.9% mesh (83.92 i/f from 93.86), +1.1% canada, +0.4% random; EXP-030 FCMP elimination made adding pre-Clinger checks safe | **Accepted** | 2026-05-27 |
| EXP-032 | `sxtw` elimination via `__builtin_unreachable`/`ffc_digit_val` and Pattern C unsigned cast | mesh | i/f unchanged at 93.86 (sxtw persists in always_inline context; GCC RTL inserts sign-extend before VRP applies; Pattern C works in isolation but not inlined) | **Rejected** | 2026-05-27 |
| EXP-031 | `(uint32_t)` casts in digit scan to eliminate `and`/`sxtw` extension instructions | mesh | −0.3% mesh, +0.2% canada, +0.5% random (GCC substitutes `sxtw` for `and x0,x0,#0xff`; same i/f; ARM64 VRP cannot prove non-negativity through `ffc_is_integer` check) | **Rejected** | 2026-05-27 |
| EXP-030 | `FFC_ROUNDS_TO_NEAREST` compile-time macro eliminates 7-instruction FCMP chain | mesh, canada, random | +2.4% mesh, +1.8% canada, +0.8% random (i/f −7 on all datasets) | **Accepted** | 2026-05-27 |
| EXP-029 | Early mantissa guard in `ffc_rounds_to_nearest` to skip FCMP for large mantissa | canada | No change — GCC reordered integer check to after FCMP chain; assembly byte-for-byte identical to EXP-028 | **Rejected** | 2026-05-27 |
| EXP-028 | Extend integer nested-ifs to 5 levels (mesh 5-digit integer parts) | mesh | +7.9% mesh, +0.7% canada, +0.4% random (eliminates while-loop back-branch for 5-digit integer parts common in mesh 3D coordinates) | **Accepted** | 2026-05-27 |
| EXP-027 | Bit-shift mantissa check `!(mantissa >> 53)` vs `movz+cmp` | mesh | +2.8% mesh, −0.8% canada (cmp xzr, x1, lsr #53 removes movz pre-execution freedom; canada IPC 6.75→6.67) | **Rejected** | 2026-05-27 |
| EXP-026 | Straight-line integer scan: 4-level nested-ifs replace while loop for 1–4 digits | random, canada, mesh | +4.2% random, +7.4% canada, +2.0% mesh (all positive; no SWAR call overhead unlike EXP-018) | **Accepted** | 2026-05-27 |
| EXP-025 | Outer `pns.mantissa <= MAX_MANTISSA_FAST_PATH` guard before Clinger call in `ffc_from_chars_advanced` | random | +2.3% random, +0.9% canada, **−17.4% mesh** (3 new instructions before volatile load delay 16-cycle FCMP chain by ~3 cycles → +3.18 c/f; same root cause as EXP-021) | **Rejected** | 2026-05-27 |
| EXP-024 | Branchless sign detection `int neg = (*p == '-'); p += neg` | canada | −9.9% random, −8.9% canada, −14.2% mesh (cinc creates data dep on first digit ptr, kills speculative load) | **Rejected** | 2026-05-27 |
| EXP-023 | Branchless sign detection in `ffc_from_chars_advanced_impl` | canada | −13.2% random, −11.9% canada, −15.7% mesh (bitwise-OR forces full eval for unsigned floats) | **Rejected** | 2026-05-27 |
| EXP-022 | Hoist `ffc_b10_to_b2` before UMULH in `ffc_compute_float` | all | +0.9% random, −0.1% mesh (OOO already hides latency; i/f unchanged) | **Rejected** | 2026-05-27 |
| EXP-021 | Mantissa check before `ffc_rounds_to_nearest()` in Clinger | mesh | +2.5% random, −7.3% mesh (FCMP timing regression) | **Rejected** | 2026-05-27 |
| EXP-020 | AArch64 FPCR read in `ffc_rounds_to_nearest` (re-trial) | all | +1.0% random, −1.1% mesh (sub-threshold) | **Rejected** | 2026-05-27 |
| EXP-019 | Precomputed lookup table for ffc_b10_to_b2 | all | −5.3% mesh (cache aliasing), +0.7% random | **Rejected** | 2026-05-27 |
| EXP-018 | SWAR + nested-ifs for integer-part digit scanning | all | −13.3% mesh, −7.3% canada, −6.1% random (regression) | **Rejected** | 2026-05-27 |
| EXP-017 | Outline non-nearest Clinger else block as noinline | mesh | −2.9% mesh (regression, ARM64 ABI overhead) | **Rejected** | 2026-05-27 |
| EXP-016 | Hoist `ffc_rounds_to_nearest()` before digit scanning | canada | −0.5% canada (regression) | **Rejected** | 2026-05-27 |
| EXP-015 | Unroll fraction byte-by-byte tail (3 nested ifs) | canada, mesh | +3.9% ARM mesh, +2.1% ARM canada | **Accepted** | 2026-05-27 |
| EXP-014 | 2-digit SWAR follow-up in `ffc_loop_parse_if_eight_digits` | canada | −5.9% mesh (regression, i/f bloat) | **Rejected** | 2026-05-27 |
| EXP-013 | AArch64 FPCR direct read in `ffc_rounds_to_nearest` | random | +1.6% ARM random (all positive, sub-2%) | **Parked** | 2026-05-26 |
| EXP-012 | Combined exponent range check in Clinger fast path | mesh | +4.6% ARM mesh, +1.5% ARM random | **Accepted** | 2026-05-26 |
| EXP-011 | Remove `fraction_part_start` from `ffc_parsed` struct | all | −10.7% ARM mesh (regression) | **Rejected** | 2026-05-26 |
| EXP-010 | `ffc_cold` attribute on infnan/digit_comp | all | −13.7% ARM mesh (regression) | **Rejected** | 2026-05-26 |
| EXP-009 | FFC_IMPL_INLINE force inline on declarations | all | +22.1% ARM mesh, +9.7% x86 random | **Accepted** | 2026-05-26 |
| EXP-008 | Cache `ffc_rounds_to_nearest()` in local var | x86 random | −1.2% x86 random (regression) | **Rejected** | 2026-05-26 |
| EXP-007 | Guard 4-digit SWAR with first-byte digit check | x86 random | −3.9% ARM mesh (regression) | **Rejected** | 2026-05-26 |
| EXP-006 | Local vars in `too_many_digits` path for GCC DSE | x86 canada | +2.2% x86 canada | **Accepted** | 2026-05-26 |
| EXP-005 | Static const options for compile-time format specialization | all | −11% x86 mesh (regression) | **Rejected** | 2026-05-26 |
| EXP-004 | `__builtin_expect` branch hints on 4 hot branches | all | −7.2% ARM canada (regression) | **Rejected** | 2026-05-26 |
| EXP-003 | Constant-format specialization via `ffc_from_chars_double` restructure | all | −5.7% mesh (regression) | **Rejected** | 2026-05-26 |
| EXP-002 | 2-digit SWAR + integer SWAR | all | −18% random (regression) | **Rejected** | 2026-05-26 |
| EXP-001 | 4-digit SWAR follow-up | canada, mesh | Scored: x86 +8.7% canada, +2.4% mesh; ARM +9.5% canada, +6.5% mesh. (+29%/+18% were laptop discovery runs, not scored) | **Accepted** | 2026-05-26 |

## Evidence retained for the accepted experiments

"Counters" means the instruction and cycle counts the benchmark itself prints (i/f, c/f, IPC),
quoted in the log entry. They are not a sampling profile.

| Experiment | Second verification retained |
|---|---|
| EXP-063, EXP-062 | None. Accepted on interleaved timing; no profile step was run. Some solo rows regressed by more than 1% (EXP-062 random −1.4% and −2.4%; EXP-063 clang mesh −1.2% and −1.8%), which the present rule would not accept without a noise floor that covers them |
| EXP-059 | Profile files and raw `perf stat` top-down output in `experiments/EXP-059/` (one Intel machine, a fast_float-only microbenchmark), plus a four-agent review result |
| EXP-053 | Counters only; no profile retained |
| EXP-052 | None. The entry's profile step is two sentences without data |
| EXP-050 | Counters only. Headline corrected in the entry from +34% to +3% to +5% |
| EXP-049 | Not applicable: infrastructure, no code path changed |
| EXP-044, EXP-042, EXP-039, EXP-033, EXP-030, EXP-028, EXP-015, EXP-012, EXP-009, EXP-006 | Counters only; no sampling profile retained |
| EXP-026 | `perf stat` summary and one symbol share quoted in the entry; no raw profile retained |
| EXP-001 | None retained |

## Status key

| Status | Meaning at the time |
|--------|---------|
| **Accepted** | Timing improved and the change was kept in the target's fork |
| **Rejected** | No improvement, or a regression; change reverted |
| **Parked** | A real signal that was not kept: below 2%, or good on one architecture and bad on another |

New rounds use the verdicts defined in AGENTS.md.
