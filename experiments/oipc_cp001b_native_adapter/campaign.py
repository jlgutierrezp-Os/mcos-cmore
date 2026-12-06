#!/usr/bin/env python3
"""Run CP06 Python and Wolfram benchmarks as child processes on one host."""
from __future__ import annotations

import argparse
import json
import math
import os
import platform
import shutil
import statistics
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BENCH = ROOT / "experiments/oipc_cp001b_native_adapter/benchmark.py"
WOLFRAM = ROOT / "experiments/oipc_cp001b_native_adapter/benchmark_wolfram.wls"
WARMUPS = 5
REPEATS = 30
PROFILE = "CP-OIPC-SAME-HOST-DIFFERENTIAL/1.0.0"
ORDER = (("python", "wolfram"), ("wolfram", "python"),
         ("wolfram", "python"), ("python", "wolfram"))
DOMAINS = ("calculation", "serialization", "response")


class CampaignError(RuntimeError):
    pass


def nearest_rank(values: list[int]) -> int:
    if not values:
        raise CampaignError("cannot summarize an empty sample")
    return sorted(values)[max(0, math.ceil(0.95 * len(values)) - 1)]


def run_order(rounds: int) -> list[tuple[str, ...]]:
    if type(rounds) is not int or rounds < 4:
        raise ValueError("rounds must be an integer >= 4")
    return [ORDER[index % len(ORDER)] for index in range(rounds)]


def invoke(engine: str, *, wolframscript: str, timeout: int) -> dict:
    if engine == "python":
        command = [sys.executable, str(BENCH), "--warmups", str(WARMUPS),
                   "--repeats", str(REPEATS)]
    elif engine == "wolfram":
        executable = shutil.which(wolframscript) if os.path.sep not in wolframscript else wolframscript
        if not executable:
            raise CampaignError(f"wolframscript executable not found: {wolframscript}")
        command = [executable, "-file", str(WOLFRAM)]
    else:
        raise CampaignError(f"unsupported engine: {engine}")

    started = time.perf_counter_ns()
    completed = subprocess.run(command, cwd=ROOT, capture_output=True, text=True,
                               encoding="utf-8", errors="strict", timeout=timeout,
                               check=False)
    elapsed = time.perf_counter_ns() - started
    if completed.returncode != 0:
        raise CampaignError(
            f"{engine} exited {completed.returncode}; stderr={completed.stderr[-4000:]!r}; "
            f"stdout={completed.stdout[-1000:]!r}"
        )
    try:
        receipt = json.loads(completed.stdout)
    except json.JSONDecodeError as exc:
        raise CampaignError(
            f"{engine} stdout is not one JSON receipt: {exc}; "
            f"stdout_tail={completed.stdout[-1000:]!r}; "
            f"stderr_tail={completed.stderr[-1000:]!r}"
        ) from exc
    if receipt.get("status") != "PASS":
        raise CampaignError(f"{engine} receipt status is not PASS")
    return {
        "engine": engine,
        "process_wall_ns": elapsed,
        "command": command,
        "receipt": receipt,
        "stderr": completed.stderr,
    }


def timing_samples(run: dict, workload: str, domain: str) -> list[int]:
    item = run["receipt"]["workloads"][workload]
    if run["engine"] == "python":
        key = {"calculation": "calculation_ns",
               "serialization": "serialization_ns",
               "response": "response_ns"}[domain]
        return [int(value) for value in item[key]["samples"]]
    key = {"calculation": "calculation_seconds",
           "serialization": "serialization_seconds",
           "response": "response_seconds"}[domain]
    return [round(float(value) * 1_000_000_000) for value in item[key]["samples"]]


def validate_equivalence(runs: list[dict]) -> dict:
    by_engine = {engine: [run for run in runs if run["engine"] == engine]
                 for engine in ("python", "wolfram")}
    if not all(by_engine.values()):
        raise CampaignError("campaign did not produce receipts from both engines")
    workload_ids = tuple(by_engine["python"][0]["receipt"]["workloads"])
    if not workload_ids or any(tuple(run["receipt"]["workloads"]) != workload_ids
                               for engine_runs in by_engine.values() for run in engine_runs):
        raise CampaignError("workload identifiers/order differ between receipts")

    comparisons = {}
    for workload in workload_ids:
        engine_values = {}
        for engine, engine_runs in by_engine.items():
            entries = [run["receipt"]["workloads"][workload] for run in engine_runs]
            digests = {entry["result_sha256"] for entry in entries}
            result_sizes = {entry["result_utf8_bytes"] for entry in entries}
            envelope_sizes = {entry["serialized_utf8_bytes"] for entry in entries}
            if len(digests) != 1 or len(result_sizes) != 1 or len(envelope_sizes) != 1:
                raise CampaignError(f"{engine}/{workload}: non-deterministic digest or byte count")
            engine_values[engine] = {
                "digest": next(iter(digests)),
                "result_utf8_bytes": next(iter(result_sizes)),
                "serialized_utf8_bytes": next(iter(envelope_sizes)),
            }
        if engine_values["python"] != engine_values["wolfram"]:
            raise CampaignError(f"cross-engine result mismatch for {workload}")

        domain_stats = {}
        for domain in DOMAINS:
            values = {
                engine: [sample for run in by_engine[engine]
                         for sample in timing_samples(run, workload, domain)]
                for engine in ("python", "wolfram")
            }
            medians = {engine: int(statistics.median(samples))
                       for engine, samples in values.items()}
            domain_stats[domain] = {
                "unit": "ns",
                "python": {"samples": len(values["python"]), "median_ns": medians["python"],
                           "p95_ns": nearest_rank(values["python"])},
                "wolfram": {"samples": len(values["wolfram"]), "median_ns": medians["wolfram"],
                            "p95_ns": nearest_rank(values["wolfram"])},
                "wolfram_over_python_median_ratio":
                    (medians["wolfram"] / medians["python"]) if medians["python"] else None,
            }
        comparisons[workload] = {**engine_values, "timings": domain_stats}
    process = {}
    for engine, engine_runs in by_engine.items():
        samples = [int(run["process_wall_ns"]) for run in engine_runs]
        process[engine] = {"samples": samples, "median_ns": int(statistics.median(samples)),
                           "p95_ns": nearest_rank(samples)}
    return {"workloads": comparisons, "process_wall": process,
            "result_equivalence": "PASS"}


def execute(*, rounds: int, wolframscript: str, timeout: int) -> dict:
    schedule = run_order(rounds)
    runs = []
    for round_index, order in enumerate(schedule, start=1):
        for engine in order:
            item = invoke(engine, wolframscript=wolframscript, timeout=timeout)
            item["round"] = round_index
            item["position_in_round"] = order.index(engine) + 1
            runs.append(item)
    summary = validate_equivalence(runs)
    return {
        "checkpoint": "CP-OIPC-001B-06B",
        "profile": PROFILE,
        "status": "PASS",
        "started_at_utc": datetime.now(timezone.utc).isoformat(),
        "host": {"system": platform.system(), "release": platform.release(),
                 "machine": platform.machine(), "processor": platform.processor(),
                 "logical_cpu_count": os.cpu_count(), "node": platform.node(),
                 "python": platform.python_version()},
        "configuration": {"rounds": rounds, "warmups_per_process": WARMUPS,
                          "repeats_per_process": REPEATS,
                          "order_schedule": [list(order) for order in schedule],
                          "process_timer": "time.perf_counter_ns",
                          "domain_unit": "nanoseconds"},
        "runs": runs,
        "summary": summary,
        "interpretation_constraints": [
            "Both engines were launched as child processes by this same host-side controller.",
            "process_wall_ns includes process launch, warmups, benchmark execution and receipt emission; it is not pure startup latency.",
            "Kernel timing domains exclude process startup and transport.",
            "Wolfram AbsoluteTiming resolution may limit interpretation of very short operations; retain raw samples and avoid overclaiming.",
            "This finite four-workload campaign is not full symbolic/linear-algebra parity or Unicode 18 conformance.",
            "Matching finite outputs do not constitute a formal proof.",
            "No Wolfram retirement, production readiness or production activation is inferred."
        ]
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rounds", type=int, default=4)
    parser.add_argument("--wolframscript", default="wolframscript")
    parser.add_argument("--timeout", type=int, default=300)
    parser.add_argument("--output", default="cp06b-same-host-receipt.json")
    args = parser.parse_args()
    if args.timeout < 1:
        parser.error("--timeout must be >= 1")
    try:
        receipt = execute(rounds=args.rounds, wolframscript=args.wolframscript,
                          timeout=args.timeout)
    except (CampaignError, subprocess.TimeoutExpired, OSError, ValueError) as exc:
        parser.exit(2, f"CAMPAIGN_FAIL: {exc}\n")
    rendered = json.dumps(receipt, ensure_ascii=False, sort_keys=True,
                          separators=(",", ":"), allow_nan=False)
    output = Path(args.output).resolve()
    output.write_text(rendered + "\n", encoding="utf-8", newline="\n")
    print(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
