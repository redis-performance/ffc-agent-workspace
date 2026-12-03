# Hypothesis

Passing only the scalar fields consumed by ffc's bigint fallback will remove GCC's pre-branch stack stores for the parsed aggregate and improve the random dataset's ffc throughput by at least 2% and beyond the measured A/A floor.

# Change

In `ffc/src/ffc.h`, pass `pns.exponent`, `pns.mantissa`, and the two digit spans as their existing start pointer and length fields at the `am.power2 < 0` call to `ffc_digit_comp`. In `ffc/src/digit_comparison.h`, make those six fields explicit arguments alongside `am` and `vk`. Pass only the four span fields onward to `ffc_parse_mantissa`, replacing its accesses to `num` with the corresponding parameters. Keep the exponent parameter's existing 64-bit type and perform the original cast to `int32_t` in `ffc_scientific_exponent`'s caller. Preserve the exact start pointers, lengths, null checks, and rounding operations. JSON and configurable decimal separators keep their original spans.

# Expected effect and where

The conversion path can carry the fields as scalar SSA values through the `am.power2` test. Any stack arguments required by the ABI for the explicit fields can be emitted solely on entry to the bigint fallback. The expected result is fewer aggregate stores on the random dataset's ordinary successful conversion path. CPU-perf library status reported list revision `3f2337bf7cb1` and 247 of 287 sources indexed. Its answer to the cold-argument question returned a structure-layout paper and no GCC evidence for this call site. The prediction remains provisional pending compiler output. [Cache-Conscious Structure Definition, pp. 1, 4](https://www.microsoft.com/en-us/research/wp-content/uploads/2016/12/definition_distr.pdf)

# Risk

GCC may already scalarize the aggregate, or the explicit parameters may extend the live ranges of the span fields and introduce new spills. Stack argument setup could also increase fallback cost on a dataset with more difficult conversions.

# How to prove it wrong

Use the same GCC and flags for the baseline and candidate and inspect the generated ffc conversion path in both timed binaries, including any GCC clones. Locate stack stores attributable to the parsed aggregate before the fallback branch and check whether they disappear. The mechanism is falsified if the stores were absent or persist, regardless of measured throughput. After the correctness gate, time the binaries interleaved on core 3 against the same-day A/A floor. Reject if the ffc random row misses the improvement gate or another row exceeds its allowed regression. For second verification, compare the parser's sampling profiles or TMA breakdowns from the timed binaries if available.
