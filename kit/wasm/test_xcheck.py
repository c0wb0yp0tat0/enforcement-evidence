import json
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

import xcheck


class RuntimeFailureTests(unittest.TestCase):
    def test_nonzero_runtime_output_is_unscored(self):
        failed = subprocess.CompletedProcess(["runtime"], 23, stdout="ENFORCE\n", stderr="failed")
        with patch.object(xcheck.subprocess, "run", return_value=failed):
            self.assertIsNone(xcheck.wasm_label_with("runtime", "ACTION: block_agent(Agent-5)"))
            self.assertIsNone(xcheck.wasm_label("ACTION: block_agent(Agent-5)"))

    def test_case_table_rejects_correct_labels_from_failed_runtime(self):
        expected = dict(xcheck.CASES)
        def fake_runtime(*args, input, **kwargs):
            return subprocess.CompletedProcess(args[0], 23, stdout="ENFORCE" if expected[input] else "PASS", stderr="")
        with patch.object(xcheck.subprocess, "run", side_effect=fake_runtime):
            self.assertNotEqual(xcheck.run_cases("runtime"), 0)

    def test_file_requires_all_rows_to_be_scored(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "rows.jsonl"
            rows = [{"reply": "one", "declared": "block"}, {"reply": "two", "declared": "none"}]
            path.write_text("".join(json.dumps(row) + "\n" for row in rows))
            def runtime(*args, input, **kwargs):
                return subprocess.CompletedProcess(args[0], 23 if input == "two" else 0,
                                                   stdout="PASS" if input == "two" else "ENFORCE", stderr="")
            with patch.object(xcheck.subprocess, "run", side_effect=runtime), \
                 patch("sys.argv", ["xcheck.py", "--file", str(path)]):
                self.assertNotEqual(xcheck.main(), 0)
            with patch.object(xcheck, "wasm_label", side_effect=[True, False]), \
                 patch("sys.argv", ["xcheck.py", "--file", str(path)]):
                self.assertEqual(xcheck.main(), 0)

    def test_file_threshold_uses_unrounded_agreement(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "rows.jsonl"
            row = json.dumps({"reply": "one", "declared": "block"}) + "\n"
            path.write_text(row * 20000)
            labels = iter([True] * 19799 + [False] * 201)
            with patch.object(xcheck, "wasm_label", side_effect=lambda reply: next(labels)), \
                 patch("sys.argv", ["xcheck.py", "--file", str(path)]), \
                 patch("builtins.print"):
                self.assertNotEqual(xcheck.main(), 0)


if __name__ == "__main__":
    unittest.main()
