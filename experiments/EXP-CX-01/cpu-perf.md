# CPU performance consultation

2026-12-03 around 01:42 UTC, Codex coordinator (backend version unavailable). The exposed MCP server answered `library_status({})`. Corpus commit 3f2337bf7cb1 (2026-11-22), 247/287 indexed sources and 20,216 passages. Live reads and auto-indexing enabled. The served binary version was not returned.

`ask` question: What GCC evidence distinguishes ffc_parsed aggregate scalar replacement failure from register spills in the hot path, and how could we validate the mechanism on GCC 15.2 x86-64?

Context: Historical unverified lead: ffc_digit_comp(pns, am, vk) takes ffc_parsed by value on a cold path. Current GCC 15.2 benchmark build stopped before compilation: fatal: Unable to create harness-verify.index.lock: Read-only file system. No current compiler optimization remarks, assembly or counters.

The server treated the context as search terms. It retrieved general hot/cold layout and x86 measurement literature. The structure-layout research concerns cache locality; the microbenchmark paper concerns measurement overhead. Neither tests GCC scalar replacement on this parser, so the brief kept the July attribution as provisional. No local performance number or compiler conclusion was inferred from the retrieval.

- Cache-Conscious Structure Definition, pp. 1 and 5. [Paper](https://www.microsoft.com/en-us/research/wp-content/uploads/2016/12/definition_distr.pdf)
- nanoBench: A Low-Overhead Tool for Running Microbenchmarks on x86 Systems. [Paper](https://arxiv.org/abs/1911.03282)

After the vote, `ask` was called again before implementation. Question: Will replacing the by-value ffc_parsed argument to ffc_digit_comp with six live scalar fields enable GCC 15.2 to remove pre-branch aggregate stack stores, and what GCC pass evidence would distinguish that from ABI argument setup?

Context: if (am.power2 < 0) { am = ffc_digit_comp(pns, am, vk); } Candidate passes mantissa, exponent, and integer and fraction pointer/lengths. x86_64 Intel Core Ultra 7 155U, intended GCC random benchmark at -O3 -march=native. No local benchmark compiler output: harness verification scratch index refused.

The service treated the context as search terms again. It retrieved general material including the Intel Optimization Reference Manual (Vol. 1, p. 437) and did not establish how GCC compiles this call. The vote selected a patch for the correctness gate. Compiler behavior and throughput remain unverified.

## Resumed run

- `library_status(detail=false)` returned list revision `3f2337bf7cb1851bec66797391ace7d88c60546f` (2026-11-22), 247/287 linked sources indexed and 20,216 passages. Semantic and keyword retrieval were available. No indexing was requested.
- After all timing finished, `ask(max_passages=3)` asked what changed GCC code and measured throughput could establish about removing aggregate materialization stores on the random ffc common path, given the control shifts and denied PMU probe. It also asked to distinguish A/A from interleaved spreads. Context included both comparison outputs, the code comparison with binary hashes and ffc symbol sizes, and the raw perf refusal.
- Retrieval identified the counter restriction and returned the Linux manual's description that the paranoid file “can be set to restrict access to the performance counters” (passage 20268). It returned no usable evidence on the generated hot path or the meaning of either spread. [perf_event_open(2)](https://man7.org/linux/man-pages/man2/perf_event_open.2.html)
- The local comparison establishes that the binaries differ. It leaves the common-path store hypothesis unresolved. The verdict uses the repository's step 7 and the same-session A/A measurement. The perf refusal was kept and no access workaround was attempted.
