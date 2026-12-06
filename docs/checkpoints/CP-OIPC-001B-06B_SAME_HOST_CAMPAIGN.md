# CP-OIPC-001B-06B — Same-host differential campaign

Status: EXPERIMENTAL / LOCAL EXECUTION REQUIRED / NO PRODUCTION ACTIVATION

## Purpose

Execute the CP06A Python and Wolfram benchmark programs as child processes of one controller on one physical or virtual host. CP06A receipts remain the per-engine measurement source; this controller adds balanced process-level repetition, host metadata, cross-engine equivalence gates and a single campaign receipt.

## Preconditions

- Python 3.10+ available.
- Wolfram Engine / Mathematica installation with `wolframscript` licensed and callable on the same host.
- Repository checkout contains the CP06A benchmark files at this checkpoint.
- No network access is required by the campaign runner.
- Do not run the Python and Wolfram legs on separate CI runners or different machines.

## Execute

From the repository root:

```bash
python experiments/oipc_cp001b_native_adapter/campaign.py \
  --rounds 4 \
  --wolframscript wolframscript \
  --timeout 300 \
  --output cp06b-same-host-receipt.json
```

The controller launches four independent processes per engine. The deterministic ABBA/BAAB schedule is:
1. Python → Wolfram
2. Wolfram → Python
3. Wolfram → Python
4. Python → Wolfram

Each process performs 5 warmups and 30 measured repetitions per workload. The schedule counterbalances order effects; it does not eliminate OS scheduling, thermal, cache or background-load effects.

## Acceptance gates

1. Both engines exit successfully and emit valid JSON receipts with `status=PASS`.
2. Each workload has identical SHA-256, result byte count and serialized envelope byte count across all runs and engines.
3. Each engine is deterministic across its independent process runs.
4. Raw timing samples, process wall durations, runtime metadata and command order are retained.
5. Calculation, serialization and in-process response are reported separately.
6. Process wall duration is reported separately and is explicitly not called pure startup latency.
7. Any missing executable, timeout, nonzero exit, invalid JSON, digest mismatch or byte-count mismatch fails the campaign closed.

## Measurement semantics

- Python samples use `time.perf_counter_ns`.
- Wolfram samples use `AbsoluteTiming`; the controller converts seconds to nanoseconds for unit normalization. Unit conversion does not increase timer resolution.
- `process_wall_ns` measures the complete child process invocation: launch + warmups + benchmark samples + receipt emission.
- Per-engine medians and nearest-rank p95 are calculated over the concatenated raw samples from all independent process runs.
- `wolfram_over_python_median_ratio > 1` means Wolfram's median measured duration was higher for that workload/domain. Ratios are descriptive, not universal performance claims.
- If Wolfram's timer resolution is coarse relative to a workload, report the samples as resolution-limited and do not rank that workload.

## Evidence limits

- The four CP06A workloads are finite probes, not a representative symbolic algebra / linear algebra suite.
- The NFC example is not Unicode 18 NormalizationTest conformance.
- Exact finite output agreement is not a formal proof.
- Process wall time is not a pure startup metric and includes all work in the invoked script.
- The connected Wolfram evaluator is not a substitute for this local same-host campaign.
- No dependency is added to the product runtime; no CP04 pin changes.
- No merge, release, deployment, runtime activation, Wolfram retirement or production-readiness claim is authorized.

## Receipt

The generated `cp06b-same-host-receipt.json` is the campaign evidence artifact. Preserve it unchanged; record its SHA-256 separately when attaching it to the checkpoint/PR. Do not transcribe rounded numbers in place of the raw receipt.
