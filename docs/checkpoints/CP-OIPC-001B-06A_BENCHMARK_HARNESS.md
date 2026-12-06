# CP-OIPC-001B-06A — Reproducible benchmark harness

Status: EXPERIMENTAL / LOCAL-ONLY / NO PRODUCTION ACTIVATION

## Scope
Compare the Python standard-library candidate with Wolfram as reference oracle. Keep CP04 contract, corpus, wire schema, protocol and digest pins unchanged. No runtime dependency is introduced.

## Workloads
- normalize_name_nfc: finite NFC composition sample.
- factorial_2000: exact integer factorial.
- bigint_multiply_4096: exact multiplication of large integers.
- rational_sum: exact rational arithmetic.

All workloads return UTF-8 strings. Acceptance requires exact SHA-256 equality against the fixed vectors in benchmark_contract.json. Serialization uses the same compact JSON envelope, {"value": string}, in both engines; no whitespace is emitted and Unicode is preserved as UTF-8.

## Python run
From repository root, execute:
    python experiments/oipc_cp001b_native_adapter/benchmark.py --warmups 5 --repeats 30 --output cp06-python.json

## Wolfram reference run
With wolframscript available:
    wolframscript -file experiments/oipc_cp001b_native_adapter/benchmark_wolfram.wls cp06-wolfram.json

The Wolfram script records kernel calculation time and serialization time separately. Capture external command wall time independently; it includes process startup and shell/evaluator overhead and must not be compared directly to kernel time.

## Interpretation
- Compare result digests and byte counts before comparing speed.
- Compare Python calculation_ns with Wolfram calculation_seconds after unit conversion.
- Compare serialization measurements separately; verify serialized_utf8_bytes matches in both receipts.
- Compare in-process response time (calculation + compact JSON encoding) separately; it excludes process startup and transport.
- Keep cold-start/process-launch measurements in a separate table.
- Preserve raw samples and environment metadata.
- Report median and nearest-rank p95. Do not remove outliers without recording the rule.
- A benchmark run is valid only if all result hashes match and runtime metadata is present.

## Known limitations
- The NFC workload is a finite example, not full Unicode 18 NormalizationTest conformance.
- These four workloads do not cover all symbolic algebra or linear algebra features.
- Wolfram evaluator transport is not instrumented by the local script.
- Exact result agreement is not a formal proof.
- CP04 pins and protocol are unchanged.
- No merge, release, deployment, runtime activation, or Wolfram retirement is authorized.
