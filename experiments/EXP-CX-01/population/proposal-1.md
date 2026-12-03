## Hypothesis

Passing only the digit-comparison inputs across the fallback call will eliminate GCC stores on the successful common path that exist to materialize `ffc_parsed`, improving the random ffc row by at least 2% and more than its same-session A/A noise floor.

## Change

In `ffc/src/ffc.h`, pass the mantissa, exponent, integer pointer and length, and fraction pointer and length from `ffc_from_chars_advanced` to `ffc_digit_comp` inside the existing `am.power2 < 0` branch, alongside the existing adjusted mantissa and value kind. In `ffc/src/digit_comparison.h`, use the scalar mantissa and exponent for the existing scientific-exponent calculation, keeping its explicit cast, and pass just the two pointer-length pairs to `ffc_parse_mantissa`. Replace that helper's field reads with the corresponding parameters. Preserve the parser's result layout and initialization, the span values, and the existing branches and arithmetic. Both the ordinary and JSON entry points still use the existing conversion path.

## Expected effect and where

The common path should execute fewer stores if GCC can retain values as scalars through the rare call edge. Stack argument setup for digit comparison is acceptable inside the existing fallback branch. The target is the random dataset's ffc row. Report both parsers on random, canada and mesh.

## Risk

The longer fallback argument list may increase register pressure or move spills earlier, especially on 32-bit targets. GCC may already eliminate the aggregate stores through interprocedural optimization. Preserve the fraction pointer's null sentinel and the existing integer and fraction bounds so fallback truncation and rounding use exactly the same input.

## How to prove it wrong

Run the workspace correctness gate before candidate timing. Disassemble the same optimized baseline and candidate binaries used for timing. Trace the successful common path to check whether the baseline writes aggregate fields used only by digit comparison and whether the candidate removes those stores without replacing them with equivalent spills. Identical hot-path stores refute the mechanism. Use same-session A/A and interleaved timing on the assigned core. Reject a candidate that misses the target threshold or regresses any other row by more than 1% beyond its noise floor. For independent verification, check samples at the affected parser instructions or parser-scoped TMA for reduced backend pressure from stores.

CPU-perf library status reported revision `3f2337bf7cb1`, with 247 of 287 linked sources indexed. The consultation asked how to verify GCC aggregate materialization at this call site and supplied the source-level field usage and the build blocker. It returned loosely related material and supplied no GCC output for this code, so the hypothesis rests on disassembly and timing still to be collected.
