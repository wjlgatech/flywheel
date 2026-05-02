"""Tests for patches: allowlist gates + JSON list ops + inverses."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from flywheel_loop.patches import (
    ALLOWED_OPS,
    Patch,
    apply_patch,
    register_op,
)


class TestPatchGates(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="fw_patches_"))
        self.target_rel = "data/list.json"
        target = self.tmp / self.target_rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps([["a", "x"], ["b", "y"]]) + "\n")
        self.allowlist = [self.target_rel]

    def test_unknown_op_refused_without_writing(self):
        original = (self.tmp / self.target_rel).read_text()
        patch = Patch(
            op="exec_arbitrary",
            payload={"key": "z", "value": "w"},
            target_path=self.target_rel,
        )
        result = apply_patch(patch, self.tmp, self.allowlist)
        self.assertFalse(result.success)
        self.assertIn("ALLOWED_OPS", result.reason)
        # File was not modified
        self.assertEqual((self.tmp / self.target_rel).read_text(), original)

    def test_path_outside_allowlist_refused(self):
        original = (self.tmp / self.target_rel).read_text()
        patch = Patch(
            op="json_append_to_list",
            payload={"key": "z", "value": "w"},
            target_path="other/path.json",
        )
        result = apply_patch(patch, self.tmp, self.allowlist)
        self.assertFalse(result.success)
        self.assertIn("not in mutable_paths", result.reason)
        self.assertEqual((self.tmp / self.target_rel).read_text(), original)


class TestJsonListOps(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="fw_jsonlist_"))
        self.target_rel = "data/list.json"
        target = self.tmp / self.target_rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps([["a", "x"]]) + "\n")
        self.allowlist = [self.target_rel]

    def _read(self):
        return json.loads((self.tmp / self.target_rel).read_text())

    def test_append_then_remove_round_trip(self):
        append = Patch(
            op="json_append_to_list",
            payload={"key": "b", "value": "y"},
            target_path=self.target_rel,
        )
        appended = apply_patch(append, self.tmp, self.allowlist)
        self.assertTrue(appended.success)
        self.assertEqual(self._read(), [["a", "x"], ["b", "y"]])
        self.assertIsNotNone(appended.inverse)
        self.assertEqual(appended.inverse.op, "json_remove_from_list")

        # Apply the inverse → back to original.
        reverted = apply_patch(appended.inverse, self.tmp, self.allowlist)
        self.assertTrue(reverted.success)
        self.assertEqual(self._read(), [["a", "x"]])
        self.assertEqual(reverted.inverse.op, "json_append_to_list")

    def test_append_duplicate_refused(self):
        patch = Patch(
            op="json_append_to_list",
            payload={"key": "a", "value": "x"},  # already present
            target_path=self.target_rel,
        )
        result = apply_patch(patch, self.tmp, self.allowlist)
        self.assertFalse(result.success)
        self.assertIn("already present", result.reason)

    def test_remove_missing_refused(self):
        patch = Patch(
            op="json_remove_from_list",
            payload={"key": "z", "value": "w"},
            target_path=self.target_rel,
        )
        result = apply_patch(patch, self.tmp, self.allowlist)
        self.assertFalse(result.success)
        self.assertIn("not found", result.reason)


class TestRegisterOp(unittest.TestCase):
    def test_register_duplicate_raises(self):
        with self.assertRaises(ValueError):
            register_op("json_append_to_list", lambda *a, **k: None)


if __name__ == "__main__":
    unittest.main()
