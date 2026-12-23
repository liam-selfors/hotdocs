# hotdocs-criterion: sha256:d43a4c63fcf5ac8678e0f5e8015514d534a190b5ed885f1e80983023e233489f
"""AC-PROVCHECK-019: a miss only on non-generator gate versions is
"gates differ"; a differing generator entry keeps "gate_versions differ"
(R-PROVCHECK-013)."""

import hashlib
import json
from pathlib import Path

import provenance_checker


H = "sha256:" + "1" * 64
PK = "sha256:" + "a" * 64
MANIFEST_GATES = {"verifier": "v@1", "compiler": "c@1", "generator": "g@1"}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def sha(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _python_adapter_source():
    provision_result = {
        "ok": True,
        "reason": "",
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
        "interpreter": "/fake/python",
    }
    return (
        "KIND = " + repr("python") + "\n"
        "\n"
        "def guidance():\n"
        "    return " + repr({"generator": "", "test_author": ""}) + "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return " + repr(provision_result) + "\n"
    )


def _fake_adapter_source():
    provision_result = {
        "ok": True,
        "reason": "",
        "versions": {"fakec": "2.0.0"},
        "lockfile_sha256": None,
    }
    return (
        "KIND = " + repr("fake") + "\n"
        "\n"
        "def guidance():\n"
        "    return " + repr({"generator": "G.", "test_author": "T."}) + "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return " + repr(provision_result) + "\n"
    )


def _build_fixture(repo_root):
    repo_root = Path(repo_root)
    py_adapter = _write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        _python_adapter_source(),
    )
    fake_def = _write(
        repo_root / "specs" / "architecture" / "asset-kind-fake.md",
        "# Asset kind: fake\n\nA fixed definition for tests.\n",
    )
    fake_adapter = _write(
        repo_root / "gen" / "kind-fake" / "kind_fake.py",
        _fake_adapter_source(),
    )
    _write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "assets: [fake:static/a.fake]\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A fixture component.\n",
    )

    p_entry = {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": sha(py_adapter),
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
    }
    fake_entry = {
        "kind": "fake",
        "path": "static/a.fake",
        "definition_sha256": sha(fake_def),
        "adapter_sha256": sha(fake_adapter),
        "versions": {"fakec": "2.0.0"},
        "lockfile_sha256": None,
    }
    assets = [p_entry, fake_entry]

    manifest = {
        "spec_bundle_hash": H,
        "spec_bundle_parts": None,
        "model_pin": "claude-sonnet-5",
        "prompt_version": "v1",
        "retry_feedback": None,
        "generation": {
            "mode": "single",
            "generator_version": "g@1",
            "transcript_sha256": None,
            "turns": 1,
            "tool_calls": 0,
            "isolation": None,
        },
        "attempts": 1,
        "attempt_history": [],
        "pipeline_version": "v1",
        "gate_versions": dict(MANIFEST_GATES),
        "provenance_hit": False,
        "generated_at": "2026-01-01T00:00:00Z",
        "verification_run_id": "foo-attempt-1",
        "verification_report": {"criteria": []},
        "license_scan": {},
        "secret_scan": {},
        "assets": assets,
        "drivers": [],
        "code_files": {},
        "depends_on": [],
    }
    text = json.dumps(manifest, indent=2)
    _write(repo_root / "gen" / "foo" / ".provenance.json", text)
    _write(repo_root / "verification" / "foo" / ".provenance.json", text)
    return repo_root


def test_non_generator_gate_changes_are_gates_differ(tmp_path):
    repo_root = _build_fixture(tmp_path / "repo")

    for supplied in (
        {"verifier": "v@2", "compiler": "c@1", "generator": "g@1"},
        {"verifier": "v@2", "compiler": "c@2", "generator": "g@1"},
    ):
        result = provenance_checker.check_provenance(
            "comp-foo", H, supplied, repo_root
        )
        assert field(result, "hit") is False, supplied
        assert field(result, "reason") == "gates differ", supplied


def test_differing_generator_keeps_gate_versions_differ(tmp_path):
    repo_root = _build_fixture(tmp_path / "repo")

    result = provenance_checker.check_provenance(
        "comp-foo",
        H,
        {"verifier": "v@2", "compiler": "c@1", "generator": "g@2"},
        repo_root,
    )
    assert field(result, "hit") is False
    assert field(result, "reason") == "gate_versions differ"