"""Experimental native ANSCo -> MCOS adapter; local-only, opt-in, non-production."""
from __future__ import annotations
import base64, hashlib, json, sqlite3, uuid, sys
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from mcos.core import JsonlStore, MathObject
from mcos.cp04_contract import normalize_name, factorial_exact, ContractError
from experiments.oipc_cp001b_native_adapter.strict_wire import canonical_json_bytes, strict_json_loads

PROTOCOL_VERSION = "cp-oipc-001b-05/1.0.0"
CONTRACT_BLOB_SHA = "a8d0d3e0fe446fcf09b7e7107e6edb40a2be22aa"
CORPUS_BLOB_SHA = "04fe8c46d9088e105d829bf33b51f3be8024eb2f"
_SHA = set("0123456789abcdef")

class AdapterConflict(ValueError):
    """Same idempotency key was reused for a different canonical request."""
class AdapterReconciliationRequired(RuntimeError):
    """An earlier execution is incomplete/uncertain; no automatic replay is safe."""


def integer_to_decimal(value):
    """Convert an exact non-negative integer without Python's global digit limit."""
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

def parse_request_bytes(raw: bytes) -> dict:
    """Parse a request with duplicate-key and restricted-number rejection."""
    value = strict_json_loads(raw)
    if not isinstance(value, dict):
        raise ValueError("request root must be an object")
    return value

def _digest(value: Any) -> str:
    return hashlib.sha256(canonical_json_bytes(value)).hexdigest()

def _validate_request(request: Any) -> str:
    required = {"protocol_version", "contract_blob_sha", "corpus_blob_sha", "request_id",
                "idempotency_key", "operation", "payload", "request_digest"}
    if not isinstance(request, dict) or set(request) != required:
        raise ValueError("request shape mismatch")
    if request["protocol_version"] != PROTOCOL_VERSION:
        raise ValueError("unsupported protocol version")
    if request["contract_blob_sha"] != CONTRACT_BLOB_SHA or request["corpus_blob_sha"] != CORPUS_BLOB_SHA:
        raise ValueError("CP04 pin mismatch")
    if not isinstance(request["request_id"], str):
        raise ValueError("request_id must be UUID")
    try:
        parsed_id = uuid.UUID(request["request_id"])
    except (ValueError, AttributeError) as exc:
        raise ValueError("request_id must be UUID") from exc
    if parsed_id.version not in range(1, 9) or parsed_id.variant != uuid.RFC_4122:
        raise ValueError("request_id must use an RFC 4122 UUID variant and supported version")
    key = request["idempotency_key"]
    if not isinstance(key, str) or not key.strip() or len(key) > 255:
        raise ValueError("invalid idempotency_key")
    if type(request["request_digest"]) is not str or len(request["request_digest"]) != 64 or any(ch not in "0123456789abcdef" for ch in request["request_digest"]):
        raise ValueError("request_digest must be lowercase SHA-256 hex")
    if request["operation"] not in {"normalize_name", "factorial_exact"} or not isinstance(request["payload"], dict):
        raise ValueError("unsupported operation or payload")
    expected = _digest({
        "protocol_version": PROTOCOL_VERSION,
        "contract_blob_sha": CONTRACT_BLOB_SHA,
        "corpus_blob_sha": CORPUS_BLOB_SHA,
        "operation": request["operation"],
        "payload": request["payload"],
    })
    if request["request_digest"] != expected:
        raise ValueError("request digest mismatch")
    return expected

class _ReceiptLedger:
    """SQLite claim ledger; external JSONL effects are not exactly-once."""
    def __init__(self, path: str | Path):
        self.path = str(path)
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("""CREATE TABLE IF NOT EXISTS adapter_receipts (
                idempotency_key TEXT PRIMARY KEY,
                request_digest TEXT NOT NULL,
                state TEXT NOT NULL CHECK(state IN ('IN_PROGRESS','SUCCEEDED','UNCERTAIN')),
                result_json TEXT
            )""")

    def claim(self, key: str, digest: str):
        with closing(sqlite3.connect(self.path, timeout=30, isolation_level=None)) as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT request_digest,state,result_json FROM adapter_receipts WHERE idempotency_key=?", (key,)).fetchone()
            if row:
                if row[0] != digest:
                    db.execute("ROLLBACK")
                    raise AdapterConflict("IDEMPOTENCY_KEY_CONFLICT")
                db.execute("COMMIT")
                if row[1] == "SUCCEEDED":
                    return "REPLAY", json.loads(row[2])
                raise AdapterReconciliationRequired("IDEMPOTENCY_STATE_REQUIRES_RECONCILIATION")
            db.execute("INSERT INTO adapter_receipts VALUES (?,?,'IN_PROGRESS',NULL)", (key,digest))
            db.execute("COMMIT")
            return "NEW", None

    def finish(self, key: str, result: dict):
        with closing(sqlite3.connect(self.path, timeout=30, isolation_level=None)) as db:
            db.execute("BEGIN IMMEDIATE")
            cursor = db.execute("UPDATE adapter_receipts SET state='SUCCEEDED', result_json=? WHERE idempotency_key=? AND state='IN_PROGRESS'",
                                (canonical_json_bytes(result).decode("utf-8"), key))
            if cursor.rowcount != 1:
                db.execute("ROLLBACK")
                raise AdapterReconciliationRequired("LEDGER_FINISH_STATE_MISMATCH")
            db.execute("COMMIT")

    def uncertain(self, key: str):
        with closing(sqlite3.connect(self.path, timeout=30)) as db:
            db.execute("UPDATE adapter_receipts SET state='UNCERTAIN' WHERE idempotency_key=? AND state='IN_PROGRESS'", (key,))
            db.commit()

class ANSCoNativeAdapter:
    def __init__(self, data_dir: str | Path, ledger_path: str | Path):
        self.store = JsonlStore(data_dir)
        self.ledger = _ReceiptLedger(ledger_path)

    def process(self, request: dict | bytes) -> dict:
        if type(request) is bytes:
            request = parse_request_bytes(request)
        digest = _validate_request(request)
        disposition, saved_result = self.ledger.claim(request["idempotency_key"], digest)
        if disposition == "REPLAY":
            return self._receipt(request, "REPLAY", saved_result)
        try:
            operation, payload = request["operation"], request["payload"]
            if operation == "normalize_name":
                if set(payload) != {"raw_utf8_b64"} or not isinstance(payload["raw_utf8_b64"], str):
                    raise ValueError("normalize_name payload shape mismatch")
                raw = base64.b64decode(payload["raw_utf8_b64"], validate=True)
                value = normalize_name(raw)
                object_type, formal_system = "Definition", "ANSCo_CP04_NFC"
            else:
                if set(payload) != {"n", "expected_decimal"}:
                    raise ValueError("factorial payload shape mismatch")
                value_int = factorial_exact(payload["n"])
                value = integer_to_decimal(value_int)
                if payload["expected_decimal"] != value:
                    raise ValueError("factorial producer value mismatch")
                object_type, formal_system = "SimulationResult", "ANSCo_CP04_FACTORIAL"
                value = f"factorial({payload['n']}) = {value}"
            object_id = str(uuid.uuid5(uuid.NAMESPACE_URL, "ansco-cp-oipc-001b-05:" + digest))
            obj = MathObject(
                name=value, object_type=object_type, formal_system=formal_system,
                alpha_confidence=0.4, dependencies=[], status="open", id=object_id,
                metadata={
                    "source_system": "ANSCo",
                    "protocol_version": PROTOCOL_VERSION,
                    "contract_blob_sha": CONTRACT_BLOB_SHA,
                    "corpus_blob_sha": CORPUS_BLOB_SHA,
                    "request_id": request["request_id"],
                    "request_digest": digest,
                    "idempotency_key": request["idempotency_key"],
                    "operation": operation,
                    "input_retention": "digest_only",
                    "canonicalization": "NFC+Unicode_White_Space_trim" if operation == "normalize_name" else "exact_integer_factorial",
                },
            ).to_dict()
            self.store.add_node(obj)
            result = {"object_id": object_id, "operation": operation, "canonical_value": value}
            self.ledger.finish(request["idempotency_key"], result)
            return self._receipt(request, "APPLIED", result)
        except Exception:
            self.ledger.uncertain(request["idempotency_key"])
            raise

    @staticmethod
    def _receipt(request: dict, status: str, result: dict) -> dict:
        return {
            "receipt_schema_version": "cp-oipc-001b-05/receipt/1.0.0",
            "executed_at_utc": datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z"),
            "runtime": {"implementation": sys.implementation.name, "version": sys.version.split()[0]},
            "protocol_version": PROTOCOL_VERSION,
            "contract_blob_sha": CONTRACT_BLOB_SHA,
            "corpus_blob_sha": CORPUS_BLOB_SHA,
            "request_id": request["request_id"],
            "idempotency_key": request["idempotency_key"],
            "request_digest": request["request_digest"],
            "status": status,
            "result": result,
            "result_digest": _digest(result),
        }
