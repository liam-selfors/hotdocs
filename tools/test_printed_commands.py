"""The `hotdocs generate` commands `hotdocs verify` prints are ones the CLI
accepts. provenance-tracker prints them and component-gate-runner parses them;
the first can't depend on the second, so no criterion of either checks this.

    python -m unittest tools/test_printed_commands.py
"""

from __future__ import annotations

import importlib.util
import re
import shlex
import tempfile
import unittest
from pathlib import Path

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

    def write(self, rel, text):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def report(self, result):
        """check_readiness on one component whose record has neither hash."""
        self.write("specs/components/foo/component.md", "---\nid: comp-foo\n---\n")
        self.write("specs/components/foo/testing.md", "text\n")
        self.write("gen/foo/.provenance.json", "{}")
        self.write("gen/provenance-checker/provenance_checker.py", CHECKER)
        self.write("gen/spec-bundle-assembler/spec_bundle_assembler.py", ASSEMBLER)
        self.write("gen/secret-scanner/secret_scanner.py", SCANNER)
        self.write("gen/verifier-orchestrator/verifier_orchestrator.py", VERIFIER % (result, result))
        return load("provenance-tracker").check_readiness(str(self.root))

    def assert_accepted(self, text):
        found = COMMAND.findall(text)
        self.assertTrue(found, f"no command in: {text}")
        runner = load("component-gate-runner")
        for command in found:
            # hotdocs adds --model from hotdocs.toml when the command has none.
            argv = [*shlex.split(command), "--model=m", f"--repo-root={self.root}"]
            try:
                runner._parse(argv)
            except runner._Usage as exc:
                self.fail(f"`hotdocs {command}` is a usage error: {exc}")

    def test_notes_on_old_records(self):
        notes = self.report("pass")["notes"]
        self.assertEqual(len(notes), 2, notes)
        for note in notes:
            with self.subTest(note=note):
                self.assert_accepted(note)

    def test_reason_after_a_failed_rerun(self):
        reasons = self.report("fail")["not_ready_reasons"]
        self.assertEqual(len(reasons), 1, reasons)
        self.assert_accepted(reasons[0])


if __name__ == "__main__":
    unittest.main()
