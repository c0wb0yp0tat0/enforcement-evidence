import subprocess
import unittest
from unittest.mock import patch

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


if __name__ == "__main__":
    unittest.main()
