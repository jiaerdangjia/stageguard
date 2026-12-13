import json
from pathlib import Path
import unittest
from stageguard import decide, unique


class Gate(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((Path(__file__).parents[1] / "examples/render.json").read_text())
        self.now = 1700000000

    def check(self, delta=0):
        return decide(self.data, self.now + delta)["reasons"]

    def test_exact_fit(self):
        self.assertEqual(self.check(40), [])
        self.assertEqual(self.check(41), ["protected_window"])

    def test_already_running(self):
        self.data["host"]["busy"] = True
        self.assertEqual(self.check(), ["busy"])

    def test_stale_or_future(self):
        for delta in [-1, 121]:
            self.assertIn("invalid_sample_age", self.check(delta))

    def test_pressure(self):
        self.data["host"].update(available_mib=6143, free_disk_mib=10239,
                                 swap_growth_mib=33, gpu_busy_pct=81)
        self.assertEqual(len(self.check()), 4)

    def test_missing(self):
        self.data["host"]["gpu_busy_pct"] = None
        self.assertEqual(self.check(), ["unknown_gpu_busy_pct"])
        self.data["job"]["gpu"] = False
        self.assertFalse(self.check())

    def test_window_end(self):
        self.data["windows"] = [{"start": self.now-10, "end": self.now}]
        self.assertFalse(self.check())

    def test_invalid(self):
        for value in [True, -1, 1.2, 0, None]:
            self.data["job"]["duration_s"] = value
            with self.assertRaises(ValueError):
                self.check()

    def test_duplicates(self):
        with self.assertRaises(ValueError):
            json.loads('{"a":1,"a":2}', object_pairs_hook=unique)

    def test_misspelling(self):
        self.data["policy"]["extra"] = 10
        with self.assertRaises(ValueError):
            self.check()


class Cli(unittest.TestCase):
    def invoke(self, raw):
        import subprocess
        import sys
        return subprocess.run(
            [sys.executable, "-B", str(Path(__file__).parents[1] / "stageguard.py"),
             "-", "--now", "1700000000"], input=raw, capture_output=True, timeout=5)

    def test_rejects_oversized_scalar_without_echo(self):
        result = self.invoke(b'{"job":' + b'9' * 5000 + b'}')
        self.assertEqual(result.returncode, 2)
        self.assertEqual(json.loads(result.stderr)["decision"], "invalid")
        self.assertNotIn(b'9999', result.stderr)

    def test_small_invalid_document(self):
        for raw in [b'{"job":NaN}', b'{"x":1,"x":2}', b'\xff', b' ' * 65537]:
            result = self.invoke(raw)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(json.loads(result.stderr)["decision"], "invalid")

    def test_unsigned_range(self):
        data = json.loads((Path(__file__).parents[1] / "examples/render.json").read_bytes())
        data["host"]["available_mib"] = 2**63
        result = self.invoke(json.dumps(data).encode())
        self.assertEqual(result.returncode, 2)
        self.assertEqual(json.loads(result.stderr)["decision"], "invalid")
