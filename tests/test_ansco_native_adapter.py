import base64, hashlib, json, tempfile, unittest, uuid
from pathlib import Path
from mcos.ansco_adapter import (
    ANSCoNativeAdapter, AdapterConflict, AdapterReconciliationRequired,
    PROTOCOL_VERSION, CONTRACT_BLOB_SHA, CORPUS_BLOB_SHA, canonical_json_bytes
)

def make_request(operation="normalize_name", key="case-1", payload=None):
    payload = payload if payload is not None else {"raw_utf8_b64": base64.b64encode(" e\u0301 ".encode()).decode()}
    core = {"protocol_version": PROTOCOL_VERSION, "contract_blob_sha": CONTRACT_BLOB_SHA,
            "corpus_blob_sha": CORPUS_BLOB_SHA, "operation": operation, "payload": payload}
    digest = hashlib.sha256(canonical_json_bytes(core)).hexdigest()
    return {**core, "request_id": str(uuid.uuid4()), "idempotency_key": key, "request_digest": digest}

class ANSCoNativeAdapterTests(unittest.TestCase):
    def test_native_name_mapping_and_persistence(self):
        with tempfile.TemporaryDirectory() as d:
            adapter = ANSCoNativeAdapter(Path(d)/"data", Path(d)/"ledger.sqlite")
            request = make_request()
            receipt = adapter.process(request)
            self.assertEqual(receipt["status"], "APPLIED")
            self.assertEqual(receipt["receipt_schema_version"], "cp-oipc-001b-05/receipt/1.0.0")
            self.assertTrue(receipt["executed_at_utc"].endswith("Z"))
            self.assertEqual(receipt["request_digest"], "98447f2c8742f617b18bbad7bc81dc7e004ab5617214f860b29e3b1b1b1c2a14")
            self.assertEqual(receipt["result"]["canonical_value"], "é")
            self.assertEqual(len(adapter.store.nodes()), 1)
            self.assertEqual(adapter.store.nodes()[0]["name"], "é")
            self.assertEqual(adapter.store.nodes()[0]["metadata"]["input_retention"], "digest_only")
            self.assertEqual(adapter.store.nodes()[0]["metadata"]["canonicalization"], "NFC+Unicode_White_Space_trim")

    def test_factorial_mapping(self):
        with tempfile.TemporaryDirectory() as d:
            adapter = ANSCoNativeAdapter(Path(d)/"data", Path(d)/"ledger.sqlite")
            req = make_request("factorial_exact", "fact-5", {"n":5,"expected_decimal":"120"})
            receipt = adapter.process(req)
            self.assertEqual(receipt["result"]["canonical_value"], "factorial(5) = 120")
            self.assertEqual(adapter.store.nodes()[0]["object_type"], "SimulationResult")

    def test_same_key_same_request_replays_without_second_write(self):
        with tempfile.TemporaryDirectory() as d:
            adapter = ANSCoNativeAdapter(Path(d)/"data", Path(d)/"ledger.sqlite")
            req = make_request()
            first = adapter.process(req)
            second = adapter.process(req)
            self.assertEqual(first["result"], second["result"])
            self.assertEqual(second["status"], "REPLAY")
            self.assertEqual(len(adapter.store.nodes()), 1)

    def test_same_key_different_payload_conflicts(self):
        with tempfile.TemporaryDirectory() as d:
            adapter = ANSCoNativeAdapter(Path(d)/"data", Path(d)/"ledger.sqlite")
            adapter.process(make_request())
            changed = make_request(key="case-1", payload={"raw_utf8_b64":base64.b64encode(b"Other").decode()})
            with self.assertRaises(AdapterConflict):
                adapter.process(changed)

    def test_contract_or_corpus_pin_mismatch_fails_closed(self):
        with tempfile.TemporaryDirectory() as d:
            adapter = ANSCoNativeAdapter(Path(d)/"data", Path(d)/"ledger.sqlite")
            req = make_request()
            req["corpus_blob_sha"] = "0"*40
            with self.assertRaises(ValueError):
                adapter.process(req)

    def test_invalid_utf8_fails_closed(self):
        with tempfile.TemporaryDirectory() as d:
            adapter = ANSCoNativeAdapter(Path(d)/"data", Path(d)/"ledger.sqlite")
            req = make_request(payload={"raw_utf8_b64":base64.b64encode(b"\xff").decode()})
            with self.assertRaises(Exception):
                adapter.process(req)
            self.assertEqual(adapter.store.nodes(), [])

    def test_bool_factorial_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            adapter = ANSCoNativeAdapter(Path(d)/"data", Path(d)/"ledger.sqlite")
            req = make_request("factorial_exact", "fact-bool", {"n":True,"expected_decimal":"1"})
            with self.assertRaises(Exception):
                adapter.process(req)
            self.assertEqual(adapter.store.nodes(), [])

if __name__ == "__main__":
    unittest.main()
