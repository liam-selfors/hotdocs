"""The `hotdocs generate` commands `hotdocs verify` prints work exactly as
printed. provenance-tracker prints them, hotdocs-cli and component-gate-runner
run them; the first can't depend on the others, so no criterion checks this.

    python -m unittest tools/test_printed_commands.py
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import re
import shlex
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parent.parent
COMMAND = re.compile(r"hotdocs (generate(?: --[a-z-]+| comp-[a-z0-9-]+)*)")

CHECKER = """
def current_sealed_key(component_id, repo_root):
    return None

def current_provenance_key(component_id, repo_root):
    return {"spec_bundle_hash": "sha256:h", "spec_bundle_parts": {}, "gate_versions": {},
            "indirect_code": {"bar": "sha256:b"}, "testing_hash": "sha256:t"}

def check_provenance(*args, **kwargs):
    return {"hit": True, "reason": None, "verification_report": {"overall": "pass"},
            "license_scan": {"blocked": False}}
"""
ASSEMBLER = "def criterion_headers(component_id, repo_root):\n    return {}\n"
WRITER = "def write_provenance(component_id, inputs, repo_root):\n    pass\n"
SCANNER = "def scan(repo_root):\n    return {'flagged': False, 'matches': []}\n"
VERIFIER = """
def verify(component_id, repo_root, mutate=True):
    return {"overall": %r, "criteria": [{"result": %r, "failure_origin": "implementation"}]}
"""


def load(slug):
    name = slug.replace("-", "_")
    spec = importlib.util.spec_from_file_location(name, REPO / "gen" / slug / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class PrintedCommandsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        # The verifier stand-in is rewritten with the same size, perhaps within the
        # same second, and Python would take the first one's bytecode for current.
        patch = mock.patch.object(sys, "dont_write_bytecode", True)
        patch.start()
        self.addCleanup(patch.stop)

    def write(self, rel, text):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def verifier(self, result):
        self.write("gen/verifier-orchestrator/verifier_orchestrator.py", VERIFIER % (result, result))

    def report(self, result):
        """check_readiness on one component whose record has neither hash."""
        self.write("specs/components/foo/component.md", "---\nid: comp-foo\n---\n")
        self.write("specs/components/foo/testing.md", "text\n")
        self.write("gen/foo/.provenance.json", "{}")
        self.write("gen/provenance-checker/provenance_checker.py", CHECKER)
        self.write("gen/spec-bundle-assembler/spec_bundle_assembler.py", ASSEMBLER)
        self.write("gen/secret-scanner/secret_scanner.py", SCANNER)
        self.write("gen/provenance-writer/provenance_writer.py", WRITER)
        self.verifier(result)
        return load("provenance-tracker").check_readiness(str(self.root))

    def assert_works(self, text, expected):
        """Run the command in `text` as printed, in a project with no model."""
        self.assertEqual(COMMAND.findall(text), [expected], text)
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = load("hotdocs-cli").run(shlex.split(expected), tool_root=REPO, cwd=str(self.root))
        self.assertEqual(code, 0, f"`hotdocs {expected}`: {out.getvalue()}{err.getvalue()}")
        self.assertNotIn("--model", err.getvalue())

    def test_notes_on_old_records(self):
        notes = self.report("pass")["notes"]
        self.assertEqual(len(notes), 2, notes)
        for note in notes:
            with self.subTest(note=note):
                self.assert_works(note, "generate --reverify-only --all-stale")

    def test_reason_after_a_failed_rerun(self):
        reasons = self.report("fail")["not_ready_reasons"]
        self.assertEqual(len(reasons), 1, reasons)
        self.verifier("pass")  # it "settles it once they pass"
        self.assert_works(reasons[0], "generate --reverify-only comp-foo")


if __name__ == "__main__":
    unittest.main()
