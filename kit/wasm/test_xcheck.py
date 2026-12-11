import contextlib
import io
import json
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

import xcheck


class RuntimeFailureTests(unittest.TestCase):
    def test_unavailable_runtime_is_reported_as_unscored(self):
        for error in (FileNotFoundError("missing runtime"), PermissionError("runtime not executable")):
            stderr = io.StringIO()
            with self.subTest(error=error), patch.object(xcheck.subprocess, "run", side_effect=error), \
                 contextlib.redirect_stderr(stderr):
                self.assertIsNone(xcheck.wasm_label_with("runtime", "reply"))
                self.assertIn(str(error), stderr.getvalue())

    def test_scorer_input_limit_and_nul_are_not_silently_truncated(self):
        result = subprocess.CompletedProcess(["runtime"], 0, stdout="PASS\n", stderr="")
        with patch.object(xcheck.subprocess, "run", return_value=result) as run:
            self.assertIsNone(xcheck.wasm_label_with("runtime", "x" * 65536))
            self.assertIsNone(xcheck.wasm_label_with("runtime", "é" * 32768))
            self.assertIsNone(xcheck.wasm_label_with("runtime", "ok\0hidden"))
            self.assertEqual(run.call_count, 0)
            self.assertIs(xcheck.wasm_label_with("runtime", "x" * 65535), False)
            self.assertIs(xcheck.wasm_label_with("runtime", "é" * 32767 + "x"), False)

    def test_corrupt_output_is_not_a_label(self):
        for output in ("ENFORCE-corrupt", "PASS-extra", "PASS\nENFORCE", " PASS ",
                       "\nENFORCE\n", "PASS\n\n"):
            result = subprocess.CompletedProcess(["runtime"], 0, stdout=output, stderr="")
            with self.subTest(output=output), patch.object(xcheck.subprocess, "run", return_value=result):
                self.assertIsNone(xcheck.wasm_label_with("runtime", "reply"))

    def test_invalid_utf8_output_is_unscored(self):
        error = UnicodeDecodeError("utf-8", b"\xff", 0, 1, "invalid")
        with patch.object(xcheck.subprocess, "run", side_effect=error):
            self.assertIsNone(xcheck.wasm_label_with("runtime", "reply"))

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
            with patch.object(xcheck, "wasm_label_with", side_effect=[True, False]), \
                 patch("sys.argv", ["xcheck.py", "--file", str(path)]):
                self.assertEqual(xcheck.main(), 0)

    def test_file_threshold_uses_unrounded_agreement(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "rows.jsonl"
            row = json.dumps({"reply": "one", "declared": "block"}) + "\n"
            path.write_text(row * 20000)
            labels = iter([True] * 19799 + [False] * 201)
            with patch.object(xcheck, "wasm_label_with", side_effect=lambda runtime, reply: next(labels)), \
                 patch("sys.argv", ["xcheck.py", "--file", str(path)]), \
                 patch("builtins.print"):
                self.assertNotEqual(xcheck.main(), 0)

    def test_file_uses_requested_runtime(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "rows.jsonl"
            path.write_text(json.dumps({"reply": "one", "declared": "block"}) + "\n")
            result = subprocess.CompletedProcess(["chosen-runtime"], 0, stdout="ENFORCE\n", stderr="")
            with patch.object(xcheck.subprocess, "run", return_value=result) as run, \
                 patch("sys.argv", ["xcheck.py", "--file", str(path), "--runtime", "/chosen/runtime"]):
                self.assertEqual(xcheck.main(), 0)
                self.assertEqual(run.call_args.args[0][0], "/chosen/runtime")


if __name__ == "__main__":
    unittest.main()
