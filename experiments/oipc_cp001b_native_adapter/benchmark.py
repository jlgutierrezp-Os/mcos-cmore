#!/usr/bin/env python3
"""CP-OIPC-001B-06A deterministic local benchmark; Python standard library only."""
from __future__ import annotations
import argparse, hashlib, json, math, os, platform, statistics, time, unicodedata
from datetime import datetime, timezone
from fractions import Fraction

PROFILE = "CP-OIPC-LOCAL-BENCHMARK/1.0.0"
EXPECTED_SHA256 = {
    "normalize_name_nfc": "4a99557e4033c3539de2eb65472017cad5f9557f7a0625a09f1c3f6e2ba69c4c",
    "factorial_2000": "c742f99e050ee797f7eaa5bdb1e3a0c07f24bdfcf52189832d95cb94de5a0c7a",
    "bigint_multiply_4096": "e1815bf67714c167a2272b20c80ce925eb65a66f25795974b23a5e996dc81b1c",
    "rational_sum": "7206826ae4526e898501033e63cb18575ecde6abd66f2a2f398ca5c28935fd48",
}

def integer_to_decimal(value: int) -> str:
    if type(value) is not int or value < 0:
        raise ValueError("expected non-negative exact integer")
    if value == 0:
        return "0"
    base, chunks = 10 ** 1000, []
    while value:
        value, remainder = divmod(value, base)
        chunks.append(remainder)
    return str(chunks[-1]) + "".join(f"{part:01000d}" for part in reversed(chunks[:-1]))

def _factorial_2000() -> str:
    value = 1
    for n in range(2, 2001):
        value *= n
    return integer_to_decimal(value)

def _bigint_multiply_4096() -> str:
    left = 1 << 4096
    return integer_to_decimal(left * (left - 1))

def _rational_sum() -> str:
    value = (Fraction(123456789, 98765431) + Fraction(314159265, 271828183)
             - Fraction(161803398, 141421357))
    return f"{value.numerator}/{value.denominator}"

def _normalize_name_nfc() -> str:
    return unicodedata.normalize("NFC", "  e\u0301  ").strip(" ")

WORKLOADS = {
    "normalize_name_nfc": _normalize_name_nfc,
    "factorial_2000": _factorial_2000,
    "bigint_multiply_4096": _bigint_multiply_4096,
    "rational_sum": _rational_sum,
}

def _p95(samples: list[int]) -> int:
    return sorted(samples)[max(0, math.ceil(0.95 * len(samples)) - 1)]

def run_benchmarks(*, warmups: int = 5, repeats: int = 30) -> dict:
    if type(warmups) is not int or warmups < 0:
        raise ValueError("warmups must be a non-negative integer")
    if type(repeats) is not int or repeats < 3:
        raise ValueError("repeats must be at least 3")
    results, all_pass = {}, True
    for name, operation in WORKLOADS.items():
        for _ in range(warmups):
            operation()
        calculation = []
        for _ in range(repeats):
            start = time.perf_counter_ns()
            value = operation()
            calculation.append(time.perf_counter_ns() - start)
        value = operation()
        encoded = value.encode("utf-8", errors="strict")
        digest = hashlib.sha256(encoded).hexdigest()
        serialized_payload = json.dumps({"value": value}, ensure_ascii=False, sort_keys=True,
                                         separators=(",", ":"), allow_nan=False).encode("utf-8")
        serialization = []
        response = []
        for _ in range(repeats):
            start = time.perf_counter_ns()
            json.dumps({"value": value}, ensure_ascii=False, sort_keys=True,
                       separators=(",", ":"), allow_nan=False).encode("utf-8")
            serialization.append(time.perf_counter_ns() - start)
            start = time.perf_counter_ns()
            response_value = operation()
            json.dumps({"value": response_value}, ensure_ascii=False, sort_keys=True,
                       separators=(",", ":"), allow_nan=False).encode("utf-8")
            response.append(time.perf_counter_ns() - start)
        conforms = digest == EXPECTED_SHA256[name]
        all_pass = all_pass and conforms
        results[name] = {
            "calculation_ns": {"samples": calculation, "median": int(statistics.median(calculation)),
                               "p95": _p95(calculation), "min": min(calculation), "max": max(calculation)},
            "serialization_ns": {"samples": serialization, "median": int(statistics.median(serialization)),
                                 "p95": _p95(serialization)},
            "response_ns": {"samples": response, "median": int(statistics.median(response)),
                            "p95": _p95(response)},
            "result_utf8_bytes": len(encoded), "serialized_utf8_bytes": len(serialized_payload),
            "result_sha256": digest,
            "expected_sha256": EXPECTED_SHA256[name], "conforms": conforms,
        }
    return {
        "checkpoint": "CP-OIPC-001B-06A", "profile": PROFILE,
        "status": "PASS" if all_pass else "FAIL", "engine": "python",
        "runtime": {"implementation": platform.python_implementation(), "version": platform.python_version(),
                    "unicode_database": unicodedata.unidata_version, "platform": platform.platform(),
                    "machine": platform.machine(), "processor": platform.processor(),
                    "logical_cpu_count": os.cpu_count()},
        "configuration": {"warmups": warmups, "repeats": repeats, "timer": "time.perf_counter_ns"},
        "started_at_utc": datetime.now(timezone.utc).isoformat(), "workloads": results,
        "limitations": ["Calculation timings exclude process startup and result serialization.",
                        "Serialization timings measure compact UTF-8 JSON encoding separately.",
                        "The NFC workload is a finite sample, not Unicode 18 conformance.",
                        "No formal proof or production readiness is established."],
    }

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--warmups", type=int, default=5)
    parser.add_argument("--repeats", type=int, default=30)
    parser.add_argument("--output")
    args = parser.parse_args()
    try:
        receipt = run_benchmarks(warmups=args.warmups, repeats=args.repeats)
    except ValueError as exc:
        parser.error(str(exc))
    rendered = json.dumps(receipt, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    if args.output:
        with open(args.output, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(rendered + "\n")
    print(rendered)
    return 0 if receipt["status"] == "PASS" else 1

if __name__ == "__main__":
    raise SystemExit(main())
