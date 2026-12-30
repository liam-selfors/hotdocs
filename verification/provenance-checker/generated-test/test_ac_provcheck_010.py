# hotdocs-criterion: sha256:c904eee8c7d423effd2a38768c7e9f1d7423846bd8b75ccc0abd69b595f83b44
"""AC-PROVCHECK-010: main(argv) implements interface/cli.md (R-PROVCHECK-006)."""

import hashlib
import json
from pathlib import Path

import pytest

import provenance_checker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _sha(data):
    return "sha256:" + hashlib.sha256(data).hexdigest()


PYTHON_ADAPTER_SRC = (
    "KIND = " + repr("python") + "\n"
    "\n"
    "PK = " + repr("sha256:") + " + " + repr("a") + " * 64\n"
    "\n"
    "\n"
    "def guidance():\n"
    "    return {" + repr("generator") + ": " + repr("") + ", "
    + repr("test_author") + ": " + repr("") + "}\n"
    "\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {\n"
    "        " + repr("ok") + ": True,\n"
    "        " + repr("reason") + ": " + repr("") + ",\n"
    "        " + repr("versions") + ": {" + repr("python") + ": " + repr("3.12.4")
    + ", " + repr("packages") + ": PK},\n"
    "        " + repr("lockfile_sha256") + ": None,\n"
    "        " + repr("interpreter") + ": " + repr("/fake/python") + ",\n"
    "    }\n"
)

COMPONENT_MD = (
    "---\n"
    "id: comp-foo\n"
    "title: Foo\n"
    "status: draft\n"
    "owners: [pipeline-team]\n"
    "depends_on: []\n"
    "---\n"
    "\n"
    "# Foo\n"
)


def _verification_report():
    return {
        "component_id": "comp-foo",
        "criteria": [],
        "requirement_results": {},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": 1.0,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 10,
        "mutation_killed": 10,
        "mutation_survivors": [],
        "assets": [],
        "drivers": [],
        "containment": "contained by the caller",
        "overall": "pass",
    }


def _license_scan():
    return {
        "component_id": "comp-foo",
        "gate_version": "ls@1",
        "evaluated": False,
        "reason": "no-reference-corpus",
        "similarity_score": None,
        "block_threshold": None,
        "blocked": False,
        "matches": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def _secret_scan():
    return {
        "scope": "full",
        "gate_version": "ss@1",
        "flagged": False,
        "matches": [],
        "allowed": [],
        "digests": [],
        "unused_allowlist_entries": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


@pytest.fixture
def repo_root(tmp_path, monkeypatch):
    root = tmp_path / "repo"
    root.mkdir()

    adapter = root / "gen" / "kind-python" / "kind_python.py"
    adapter.parent.mkdir(parents=True)
    adapter.write_bytes(PYTHON_ADAPTER_SRC.encode("utf-8"))
    pa = _sha(adapter.read_bytes())
    pk = "sha256:" + "a" * 64

    comp = root / "specs" / "components" / "foo" / "component.md"
    comp.parent.mkdir(parents=True)
    comp.write_text(COMPONENT_MD, encoding="utf-8")

    p_entry = {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": pa,
        "versions": {"python": "3.12.4", "packages": pk},
        "lockfile_sha256": None,
    }

    manifest = {
        "spec_bundle_hash": "sha256:0a1b",
        "spec_bundle_parts": None,
        "model_pin": None,
        "prompt_version": None,
        "retry_feedback": None,
        "generation": {
            "mode": "single",
            "generator_version": None,
            "transcript_sha256": None,
            "turns": None,
            "tool_calls": None,
            "isolation": None,
        },
        "attempts": 1,
        "attempt_history": [],
        "pipeline_version": "v1",
        "gate_versions": {"license_scanner": "1"},
        "provenance_hit": False,
        "generated_at": "2026-01-01T00:00:00Z",
        "verification_run_id": "foo-attempt-1",
        "verification_report": _verification_report(),
        "license_scan": _license_scan(),
        "secret_scan": _secret_scan(),
        "assets": [p_entry],
        "drivers": [],
        "code_files": {},
        "depends_on": [],
        "indirect_code": None,
        "testing_hash": None,
    }
    data = json.dumps(manifest, indent=2).encode("utf-8")
    for rel in ("gen/foo/.provenance.json", "verification/foo/.provenance.json"):
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    monkeypatch.chdir(root)
    return root


GV = json.dumps({"license_scanner": "1"})


def test_json_format_hit_equals_forms(repo_root, capsys):
    code = provenance_checker.main([
        "check", "comp-foo",
        "--spec-bundle-hash=sha256:0a1b",
        "--gate-versions=" + GV,
        "--repo-root=" + str(repo_root),
        "--format=json",
    ])
    out = capsys.readouterr().out
    assert code == 0
    result = json.loads(out)
    assert field(result, "hit") is True


def test_text_format_miss_space_forms(repo_root, capsys):
    code = provenance_checker.main([
        "check", "comp-foo",
        "--spec-bundle-hash", "sha256:ffff",
        "--gate-versions", GV,
        "--repo-root", str(repo_root),
        "--format", "text",
    ])
    out = capsys.readouterr().out
    assert code == 0
    assert "miss" in out


def _usage_cases(root):
    r = "--repo-root=" + str(root)
    good_hash = "--spec-bundle-hash=sha256:0a1b"
    good_gv = "--gate-versions=" + GV
    return {
        "missing-spec-bundle-hash": ["check", "comp-foo", good_gv, r],
        "hash-without-prefix": ["check", "comp-foo", "--spec-bundle-hash=0a1b", good_gv, r],
        "gate-versions-not-object": ["check", "comp-foo", good_hash, "--gate-versions", "[1]", r],
        "bogus-format": ["check", "comp-foo", good_hash, good_gv, r, "--format=bogus"],
        "unknown-argument": ["check", "comp-foo", good_hash, good_gv, r, "--hotdocs-smoke-unknown"],
        "repo-root-last-no-value": ["check", "comp-foo", good_hash, good_gv, "--repo-root"],
    }


@pytest.mark.parametrize("case", [
    "missing-spec-bundle-hash",
    "hash-without-prefix",
    "gate-versions-not-object",
    "bogus-format",
    "unknown-argument",
    "repo-root-last-no-value",
])
def test_usage_errors_return_2(repo_root, capsys, case):
    argv = _usage_cases(repo_root)[case]
    code = provenance_checker.main(argv)
    capsys.readouterr()
    assert code == 2