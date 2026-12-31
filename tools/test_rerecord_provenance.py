"""Tests for tools/rerecord_provenance.py, standard library only.

    python -m unittest tools/test_rerecord_provenance.py
"""

from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import io
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("rerecord_provenance", HERE / "rerecord_provenance.py")
tool = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tool)

CODE = "gen/foo/foo.py"
TEST = "verification/foo/generated-test/test_ac_foo_001.py"
BODY = "def test_ac_foo_001():\n    assert True\n"
HISTORY = [{"number": 1, "outcome": "verification_failed"}, {"number": 2, "outcome": "passed"}]
AUTHORED = {"model": "m", "attempts": 3}


def git(root, *args):
    subprocess.run(["git", *args], cwd=root, check=True, capture_output=True,
                   env={**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
                        "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"})


def code_files(component_id, root):
    return {rel: "sha256:" + hashlib.sha256((root / rel).read_bytes()).hexdigest()
            for rel in (CODE, TEST) if (root / rel).is_file()}


class RerecordTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        old = tool.REPO
        tool.REPO = self.root
        self.addCleanup(setattr, tool, "REPO", old)
        self.write(CODE, "X = 1\n")
        self.write(TEST, "# hotdocs-criterion: sha256:old\n" + BODY)
        self.manifest = {
            "spec_bundle_hash": "sha256:s", "model_pin": "m", "prompt_version": "v1",
            "retry_feedback": ["R-FOO-001"],
            "generation": {"mode": "single", "generator_version": "g1", "turns": 1},
            "attempts": 2, "attempt_history": HISTORY,
            "indirect_code": {"bar": "sha256:old"}, "testing_hash": "sha256:old",
            "code_files": code_files("comp-foo", self.root),
            "verification_report": {"mutation_score": 0.8, "criteria": [
                {"id": "AC-FOO-001", "result": "pass", "test_authoring": AUTHORED}]},
        }
        self.write("gen/foo/.provenance.json", json.dumps(self.manifest))
        git(self.root, "init", "-q")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", "one")
        self.score = 0.9
        self.verified = 0
        self.written = []

    def write(self, rel, text):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def verify(self, component_id, root, judge=None, test_author=None):
        self.verified += 1
        return {"overall": "pass", "mutation_score": self.score,
                "criteria": [{"id": "AC-FOO-001", "result": "pass"}]}

    def run_tool(self, generator="g1"):
        key = {"spec_bundle_hash": "sha256:s", "gate_versions": {"generator": generator},
               "spec_bundle_parts": {}, "indirect_code": {"bar": "sha256:new"}, "testing_hash": "sha256:new"}
        checker = SimpleNamespace(current_provenance_key=lambda c, r: key,
                                  check_provenance=lambda *a: {"hit": True})
        writer = SimpleNamespace(code_files=code_files,
                                 write_provenance=lambda c, inputs, r: self.written.append(inputs))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            ok = tool.rerecord("comp-foo", checker, writer, SimpleNamespace(verify=self.verify),
                               SimpleNamespace(scan=lambda c, repo_root: {}), SimpleNamespace(scan=lambda r: {}))
        return ok, out.getvalue()

    def refused(self, *expected, **kwargs):
        ok, out = self.run_tool(**kwargs)
        self.assertFalse(ok)
        self.assertEqual(self.written, [])
        for text in expected:
            self.assertIn(text, out)

    def test_second_attempt_and_new_header(self):
        self.write(TEST, "# hotdocs-criterion: sha256:new\n" + BODY)
        ok, _ = self.run_tool()
        self.assertTrue(ok)
        inputs = self.written[0]
        self.assertEqual(inputs["attempts"], 2)
        self.assertEqual(inputs["attempt_history"], HISTORY)
        self.assertEqual(inputs["generation_result"]["turns"], 1)
        self.assertEqual(inputs["generation_result"]["retry_feedback"], ["R-FOO-001"])
        report = inputs["verification_report"]
        self.assertEqual(report["criteria"][0]["test_authoring"], AUTHORED)
        # From this run and the files now, never from the old record.
        self.assertEqual(report["mutation_score"], 0.9)
        self.assertEqual(inputs["indirect_code"], {"bar": "sha256:new"})
        self.assertEqual(inputs["testing_hash"], "sha256:new")

    def test_header_already_committed(self):
        self.write(TEST, "# hotdocs-criterion: sha256:new\n" + BODY)
        git(self.root, "commit", "-q", "-am", "two")
        self.assertTrue(self.run_tool()[0])

    def test_changed_test_body_is_refused(self):
        self.write(TEST, "# hotdocs-criterion: sha256:new\n" + BODY.replace("True", "1"))
        self.refused(f"{TEST} changed")
        self.assertEqual(self.verified, 0)

    def test_changed_code_is_refused(self):
        self.write(CODE, "X = 2\n")
        self.refused(f"{CODE} changed")

    def test_missing_test_is_refused(self):
        (self.root / TEST).unlink()
        self.refused(f"{TEST} is missing")

    def test_no_mutation_score_is_refused(self):
        self.score = None
        self.refused("measured no mutation score")

    def test_another_generator_is_refused(self):
        self.refused("generated by g1", generator="g2")


if __name__ == "__main__":
    unittest.main()
