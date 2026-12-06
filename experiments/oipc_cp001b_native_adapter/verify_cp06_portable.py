#!/usr/bin/env python3
"""Portable CP-OIPC-001B corpus verifier; Python 3.10+, standard library only."""
from __future__ import annotations
import argparse, hashlib, json, os, platform, subprocess, sys, unicodedata
from pathlib import Path
from typing import Any
try:
    from experiments.oipc_cp001b_native_adapter.strict_wire import strict_json_loads
except ModuleNotFoundError:  # direct script execution: script directory is sys.path[0]
    from strict_wire import strict_json_loads

EXPECTED_BLOB_SHA1 = "04fe8c46d9088e105d829bf33b51f3be8024eb2f"
EXPECTED_CONTRACT_BLOB_SHA1 = "e9839b751dacbfb2a24c01461442e429051b3b8e"
EXPECTED_WIRE_SCHEMA_BLOB_SHA1 = "e39e6495645181de2987c59b66919760ec210d53"
CONTRACT_PATH = Path(__file__).with_name("interop_conformance_contract.json")
WIRE_SCHEMA_PATH = Path(__file__).with_name("wire.schema.json")
EXPECTED_SCHEMA = "1.0.0"
EXPECTED_CAMPAIGN = "CP-OIPC-001B-MATH-ADVERSARIAL-03"
EXPECTED_UCD = "18.0.0"
WHITE_SPACE = frozenset(list(range(0x0009, 0x000E)) + [0x0020, 0x0085, 0x00A0, 0x1680] + list(range(0x2000, 0x200B)) + [0x2028, 0x2029, 0x202F, 0x205F, 0x3000])

class VerificationError(ValueError):
    pass

def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = {}
    for key, value in pairs:
        if key in result:
            raise VerificationError(f"DUPLICATE_JSON_MEMBER:{key}")
        result[key] = value
    return result

def strict_json_load(path: Path) -> Any:
    return strict_json_loads(path.read_bytes())

def git_blob_sha1(raw: bytes) -> str:
    return hashlib.sha1(f"blob {len(raw)}\0".encode("ascii") + raw).hexdigest()

def expand_text(case: dict[str, Any], key: str) -> str:
    if key in case:
        value = case[key]
        if not isinstance(value, str):
            raise VerificationError(f"INVALID_CASE_TEXT:{case.get('test_id')}")
        return value
    spec = case.get(key + "_repeat")
    if not isinstance(spec, dict):
        raise VerificationError(f"MISSING_CASE_TEXT:{case.get('test_id')}")
    char, count = spec.get("character"), spec.get("count")
    if not isinstance(char, str) or len(char) != 1 or type(count) is not int or count < 0:
        raise VerificationError(f"INVALID_REPEAT_SPEC:{case.get('test_id')}")
    return char * count

def expected_text(case: dict[str, Any]) -> str | None:
    if "expected_normalized" in case:
        return case["expected_normalized"]
    spec = case.get("expected_normalized_repeat")
    if spec is None:
        return None
    char, count = spec.get("character"), spec.get("count")
    if not isinstance(char, str) or len(char) != 1 or type(count) is not int or count < 0:
        raise VerificationError(f"INVALID_EXPECTED_REPEAT:{case.get('test_id')}")
    return char * count

def normalize_name_reference(raw: bytes) -> tuple[str, str | None]:
    if len(raw) > 4096:
        return "RAW_TOO_LONG", None
    try:
        decoded = raw.decode("utf-8", errors="strict")
    except UnicodeDecodeError:
        return "INVALID_UTF8", None
    normalized = unicodedata.normalize("NFC", decoded)
    start, end = 0, len(normalized)
    while start < end and ord(normalized[start]) in WHITE_SPACE:
        start += 1
    while end > start and ord(normalized[end - 1]) in WHITE_SPACE:
        end -= 1
    value = normalized[start:end]
    if not value:
        return "EMPTY", None
    if len(value) > 256:
        return "NAME_TOO_LONG", None
    return "OK", value

def integer_to_decimal(value: int) -> str:
    if type(value) is not int or value < 0:
        raise ValueError("value must be a non-negative exact int")
    if value == 0:
        return "0"
    base = 10 ** 1000
    chunks = []
    while value:
        value, remainder = divmod(value, base)
        chunks.append(remainder)
    return str(chunks[-1]) + "".join(f"{chunk:01000d}" for chunk in reversed(chunks[:-1]))

def factorial_reference(n: Any) -> tuple[str, str | None]:
    if type(n) is not int:
        return "INVALID_TYPE", None
    if n < 0 or n > 2000:
        return "OUT_OF_RANGE", None
    value = 1
    for factor in range(2, n + 1):
        value *= factor
    return "OK", integer_to_decimal(value)

def git_context(start: Path) -> tuple[str | None, bool | None]:
    try:
        root = subprocess.run(["git", "-C", str(start), "rev-parse", "--show-toplevel"], check=True, capture_output=True, text=True, timeout=3).stdout.strip()
        commit = subprocess.run(["git", "-C", root, "rev-parse", "HEAD"], check=True, capture_output=True, text=True, timeout=3).stdout.strip()
        dirty = bool(subprocess.run(["git", "-C", root, "status", "--porcelain"], check=True, capture_output=True, text=True, timeout=3).stdout.strip())
        return commit, dirty
    except (OSError, subprocess.SubprocessError):
        return None, None

def validate_corpus(path: Path) -> dict[str, Any]:
    raw = path.read_bytes()
    actual_blob = git_blob_sha1(raw)
    if actual_blob != EXPECTED_BLOB_SHA1:
        raise VerificationError(f"CORPUS_GIT_BLOB_MISMATCH:{actual_blob}")
    contract_raw = CONTRACT_PATH.read_bytes()
    contract_blob = git_blob_sha1(contract_raw)
    if contract_blob != EXPECTED_CONTRACT_BLOB_SHA1:
        raise VerificationError(f"CONTRACT_GIT_BLOB_MISMATCH:{contract_blob}")
    contract = strict_json_load(CONTRACT_PATH)
    if contract.get("contract_type") != "CP-OIPC-001B_INTEROP_CONFORMANCE_CONTRACT" or contract.get("protocol_version") != "cp-oipc-001b-05/1.0.0":
        raise VerificationError("INTEROP_CONTRACT_IDENTITY_MISMATCH")
    schema_blob = git_blob_sha1(WIRE_SCHEMA_PATH.read_bytes())
    if schema_blob != EXPECTED_WIRE_SCHEMA_BLOB_SHA1:
        raise VerificationError(f"WIRE_SCHEMA_GIT_BLOB_MISMATCH:{schema_blob}")
    wire_schema = strict_json_load(WIRE_SCHEMA_PATH)
    if wire_schema.get("$schema") != "https://json-schema.org/draft/2020-12/schema" or len(wire_schema.get("oneOf", [])) != 3:
        raise VerificationError("WIRE_SCHEMA_DRAFT_OR_VARIANTS_MISMATCH")
    data = strict_json_load(path)
    if not isinstance(data, dict):
        raise VerificationError("CORPUS_ROOT_NOT_OBJECT")
    required = {"schema_version", "campaign_id", "unicode_policy", "limits", "name_cases", "factorial_cases"}
    if not required.issubset(data):
        raise VerificationError("CORPUS_REQUIRED_FIELD_MISSING")
    if data["schema_version"] != EXPECTED_SCHEMA:
        raise VerificationError("SCHEMA_VERSION_MISMATCH")
    if data["campaign_id"] != EXPECTED_CAMPAIGN:
        raise VerificationError("CAMPAIGN_ID_MISMATCH")
    policy, limits = data["unicode_policy"], data["limits"]
    if not isinstance(policy, dict) or policy.get("normalization") != "NFC" or policy.get("compatibility_normalization") is not False:
        raise VerificationError("UNICODE_POLICY_MISMATCH")
    if policy.get("post_normalization_length_unit") != "Unicode scalar values":
        raise VerificationError("UNICODE_LENGTH_UNIT_MISMATCH")
    if not isinstance(limits, dict) or limits.get("raw_utf8_bytes_max") != 4096 or limits.get("normalized_scalar_values_max") != 256:
        raise VerificationError("TEXT_LIMITS_MISMATCH")
    if limits.get("factorial_n_min") != 0 or limits.get("factorial_n_max") != 2000:
        raise VerificationError("FACTORIAL_LIMITS_MISMATCH")
    names, factorials = data["name_cases"], data["factorial_cases"]
    if not isinstance(names, list) or len(names) != 14:
        raise VerificationError("NAME_CASE_COUNT_MISMATCH")
    if not isinstance(factorials, list) or len(factorials) != 10:
        raise VerificationError("FACTORIAL_CASE_COUNT_MISMATCH")
    ids = []
    for case in names + factorials:
        if not isinstance(case, dict) or not isinstance(case.get("test_id"), str) or not case["test_id"]:
            raise VerificationError("CASE_ID_MISSING")
        ids.append(case["test_id"])
    if len(ids) != len(set(ids)):
        raise VerificationError("DUPLICATE_CASE_ID")
    for case in names:
        value = expand_text(case, "raw_text")
        status, normalized = normalize_name_reference(value.encode("utf-8"))
        if status != case.get("expected_status"):
            raise VerificationError(f"NAME_STATUS_MISMATCH:{case['test_id']}:{status}")
        if status == "OK" and normalized != expected_text(case):
            raise VerificationError(f"NAME_VALUE_MISMATCH:{case['test_id']}")
    for case in factorials:
        status, decimal = factorial_reference(case.get("n"))
        if status != case.get("expected_status", "OK"):
            raise VerificationError(f"FACTORIAL_STATUS_MISMATCH:{case['test_id']}:{status}")
        if status == "OK" and hashlib.sha256(decimal.encode("ascii")).hexdigest() != case.get("expected_sha256"):
            raise VerificationError(f"FACTORIAL_DIGEST_MISMATCH:{case['test_id']}")
    commit, dirty = git_context(path.parent)
    ucd = unicodedata.unidata_version
    return {
        "checkpoint": "CP-OIPC-001B-07B",
        "profile": "CP-OIPC-PORTABLE-REFERENCE/1.0.0",
        "status": "PASS_WITH_LIMITATIONS",
        "wolfram_required": False,
        "wolfram_status": "NOT_RUN_NOT_REQUIRED_FOR_PORTABLE_TIER",
        "corpus_git_blob_sha1": actual_blob,
        "conformance_contract_git_blob_sha1": contract_blob,
        "wire_schema_git_blob_sha1": schema_blob,
        "schema_version": data["schema_version"],
        "campaign_id": data["campaign_id"],
        "name_cases": {"passed": len(names), "expected": 14},
        "factorial_cases": {"passed": len(factorials), "expected": 10},
        "unique_case_ids": True,
        "unicode": {
            "required_version": EXPECTED_UCD,
            "runtime_database_version": ucd,
            "runtime_matches_required_version": ucd == EXPECTED_UCD,
            "finite_cp04_examples": "PASS",
            "full_normalization_test_suite_executed": False,
            "full_unicode_conformance": "NOT_ESTABLISHED"
        },
        "source": {"commit": commit or os.environ.get("GITHUB_SHA"), "working_tree_dirty": dirty},
        "runtime": {"implementation": platform.python_implementation(), "version": platform.python_version()},
        "deterministic_result": True
    }

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("--receipt", type=Path)
    args = parser.parse_args()
    try:
        receipt = validate_corpus(args.corpus)
        code = 0
    except (OSError, UnicodeError, json.JSONDecodeError, VerificationError, ValueError) as exc:
        receipt = {"checkpoint": "CP-OIPC-001B-07B", "profile": "CP-OIPC-PORTABLE-REFERENCE/1.0.0", "status": "FAIL", "reason": str(exc), "wolfram_required": False}
        code = 1
    rendered = json.dumps(receipt, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    print(rendered)
    if args.receipt:
        args.receipt.parent.mkdir(parents=True, exist_ok=True)
        args.receipt.write_text(rendered + "\n", encoding="utf-8")
    return code

if __name__ == "__main__":
    raise SystemExit(main())
