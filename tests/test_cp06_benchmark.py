import unittest
from experiments.oipc_cp001b_native_adapter.benchmark import EXPECTED_SHA256, run_benchmarks

class CP06BenchmarkTests(unittest.TestCase):
    def test_deterministic_workloads_match_reference_digests(self):
        receipt = run_benchmarks(warmups=0, repeats=3)
        self.assertEqual(receipt["status"], "PASS")
        self.assertEqual(set(receipt["workloads"]), set(EXPECTED_SHA256))
        for name, expected in EXPECTED_SHA256.items():
            with self.subTest(workload=name):
                item = receipt["workloads"][name]
                self.assertTrue(item["conforms"])
                self.assertEqual(item["result_sha256"], expected)
                self.assertGreaterEqual(item["calculation_ns"]["median"], 0)
                self.assertEqual(len(item["calculation_ns"]["samples"]), 3)
                self.assertEqual(len(item["serialization_ns"]["samples"]), 3)
                self.assertEqual(len(item["response_ns"]["samples"]), 3)
                self.assertEqual(item["serialized_utf8_bytes"], item["result_utf8_bytes"] + 12)

    def test_rejects_unreliable_repeat_configuration(self):
        with self.assertRaises(ValueError):
            run_benchmarks(warmups=0, repeats=2)

if __name__ == "__main__":
    unittest.main()
