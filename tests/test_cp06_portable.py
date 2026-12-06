import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).parents[1] / "experiments/oipc_cp001b_native_adapter/verify_cp06_portable.py"
CORPUS = Path(__file__).parents[1] / "experiments/oipc_cp001b_math_adversarial/corpus.json"


class PortableCP06Tests(unittest.TestCase):
    def test_pinned_corpus_passes_without_wolfram(self):
        with tempfile.TemporaryDirectory() as tmp:
            receipt = Path(tmp) / "receipt.json"
            result = subprocess.run(
                [sys.executable, str(SCRIPT), str(CORPUS), "--receipt", str(receipt)],
                capture_output=True, text=True, check=False
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            data = json.loads(receipt.read_text(encoding="utf-8"))
            self.assertEqual(data["status"], "PASS_WITH_LIMITATIONS")
            self.assertFalse(data["wolfram_required"])
            self.assertEqual(data["name_cases"], {"passed": 14, "expected": 14})
            self.assertEqual(data["factorial_cases"], {"passed": 10, "expected": 10})
            self.assertTrue(data["unique_case_ids"])
            self.assertFalse(data["unicode"]["full_normalization_test_suite_executed"])

    def test_modified_corpus_fails_blob_pin(self):
        with tempfile.TemporaryDirectory() as tmp:
            altered = Path(tmp) / "corpus.json"
            altered.write_bytes(CORPUS.read_bytes() + b" ")
            result = subprocess.run(
                [sys.executable, str(SCRIPT), str(altered)],
                capture_output=True, text=True, check=False
            )
            self.assertEqual(result.returncode, 1)
            data = json.loads(result.stdout)
            self.assertEqual(data["status"], "FAIL")
            self.assertTrue(data["reason"].startswith("CORPUS_GIT_BLOB_MISMATCH:"))

    def test_strict_wire_parser_rejects_duplicate_float_and_unsafe_values(self):
        from experiments.oipc_cp001b_native_adapter.strict_wire import strict_json_loads, StrictWireError
        for raw in (b'{"a":1,"a":2}', b'{"a":1.5}', b'{"a":NaN}', b'{"a":9007199254740992}', b'{"\\xc3\\xa9":1}'):
            with self.subTest(raw=raw):
                with self.assertRaises((StrictWireError, ValueError)):
                    strict_json_loads(raw)


if __name__ == "__main__":
    unittest.main()
