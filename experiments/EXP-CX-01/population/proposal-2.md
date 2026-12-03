## Hypothesis

Passing only the six consumed fields of `ffc_parsed` into `ffc_digit_comp` as scalars will remove aggregate-related stack stores before the digit-comparison branch in the GCC benchmark build and improve the random ffc row by at least 2% and more than its A/A floor.

## Change

In `ffc/src/ffc.h`, change the call under `am.power2 < 0` to pass the mantissa, exponent, integer pointer and length, and fraction pointer and length explicitly, followed by the existing adjusted mantissa and value kind. In `ffc/src/digit_comparison.h`, change the internal `ffc_digit_comp` signature accordingly and give `ffc_parse_mantissa` just the four span scalars alongside its existing bigint, maximum digit count and digit count output. Retain the signed exponent conversion at the existing scientific-exponent calculation, the bias removal and the rounding logic. Preserve the null fraction-pointer check and all span boundaries. The parsed structure, scanner, format handling, JSON classification and advanced entry point signatures stay intact.

## Expected effect and where

The change gives GCC independently live values at the digit-comparison call. It may let the compiler keep common-path mantissa and exponent values in registers and spill only live scalars as needed, without materializing a complete aggregate. The primary prediction concerns stack traffic along the random benchmark's usual conversion path before the rare branch.

The cpu-perf library reported commit `3f2337bf7cb1` with 247 of 287 sources indexed. The consultation asked how to distinguish scalar replacement on the common path from removal of a rare argument copy and supplied the relevant call and field usage. The GCC manual passage described how interprocedural optimization can impact callers through inlining and cloning. The build blocker left this consultation without local compiler output or counters, so the proposal treats scalar replacement as a prediction to test in the timed binary. [GCC optimization options, section 3.12](https://gcc.gnu.org/onlinedocs/gcc/Optimize-Options.html)

## Risk

The extra explicit arguments may increase register pressure or stack traffic, especially when the rare path runs. GCC may already perform equivalent scalar replacement. The signature change also creates a risk of swapping integer and fraction lengths, with errors concentrated around truncated mantissas and close rounding boundaries.

## How to prove it wrong

Compare the same GCC and flags in baseline and candidate disassembly. Trace stores attributable to the parsed result on the common path before the conditional edge into digit comparison. If the candidate removes only stores in the digit-comparison branch, or the common path already lacks aggregate stores, the predicted mechanism fails. Run the regular and supplemental ffc correctness gates before timing. Then use the same-session A/A and interleaved runs, applying the target threshold and checking all other ffc and first fastfloat rows. A timing gain requires independent sampling or TMA evidence from the timed binaries to confirm the mechanism.
