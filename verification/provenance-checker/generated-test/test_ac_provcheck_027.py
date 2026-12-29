# hotdocs-criterion: sha256:7e1ef8d6a07d7c9e04270518be37f40580f07125038d2fe738b5ee15db804365
import hashlib
import json
from pathlib import Path

import provenance_checker


REASON = "fake engine is not running"
PK = "sha256:" + "a" * 64
H = "sha256:" + "b" * 64


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def sha(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def python_adapter_source():
    result = {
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
        "    return " + repr(result) + "\n"
        "\n"
        "def layout_errors(asset_file):\n"
        "    return []\n"
        "\n"
        "def surface(asset_file):\n"
        "    return {'names': []}\n"
        "\n"
        "def asset_runner(asset_file):\n"
        "    def run(entry, args):\n"
        "        return None\n"
        "    return run\n"
        "\n"
        "def strength_sites(asset_file):\n"
        "    return []\n"
        "\n"
        "def apply_site(asset_file, site):\n"
        "    return None\n"
    )


def fake_adapter_source():
    result = {
        "ok": False,
        "reason": REASON,
        "versions": {},
        "lockfile_sha256": None,
    }
    return (
        "KIND = " + repr("fake") + "\n"
        "\n"
        "def guidance():\n"
        "    return " + repr({"generator": "G.", "test_author": "T."}) + "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return " + repr(result) + "\n"
        "\n"
        "def layout_errors(asset_file):\n"
        "    return []\n"
        "\n"
        "def surface(asset_file):\n"
        "    return {'names': []}\n"
        "\n"
        "def asset_runner(asset_file):\n"
        "    def run(entry, args):\n"
        "        return None\n"
        "    return run\n"
        "\n"
        "def strength_sites(asset_file):\n"
        "    return []\n"
        "\n"
        "def apply_site(asset_file, site):\n"
        "    return None\n"
    )


def verification_report():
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


def license_scan():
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


def secret_scan():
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


def build_repo(repo_root):
    repo_root = Path(repo_root)
    py_adapter = repo_root / "gen" / "kind-python" / "kind_python.py"
    write(py_adapter, python_adapter_source())
    definition = repo_root / "specs" / "architecture" / "asset-kind-fake.md"
    write(definition, "# Asset kind fake\n\nA fixed definition for tests.\n")
    fake_adapter = repo_root / "gen" / "kind-fake" / "kind_fake.py"
    write(fake_adapter, fake_adapter_source())
    write(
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
        "definition_sha256": sha(definition),
        "adapter_sha256": sha(fake_adapter),
        "versions": {"fakec": "2.0.0"},
        "lockfile_sha256": None,
    }
    manifest = {
        "spec_bundle_hash": H,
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
        "gate_versions": {},
        "provenance_hit": False,
        "generated_at": "2026-01-01T00:00:00Z",
        "verification_run_id": "foo-attempt-1",
        "verification_report": verification_report(),
        "license_scan": license_scan(),
        "secret_scan": secret_scan(),
        "assets": [p_entry, fake_entry],
        "drivers": [],
        "code_files": {},
        "depends_on": [],
        "indirect_code": None,
        "testing_hash": None,
    }
    text = json.dumps(manifest, indent=2)
    write(repo_root / "gen" / "foo" / ".provenance.json", text)
    write(repo_root / "verification" / "foo" / ".provenance.json", text)
    return repo_root


def test_environment_unavailable_reports_failure_message_and_records(tmp_path):
    repo_root = build_repo(tmp_path / "repo")

    result = provenance_checker.check_provenance("comp-foo", H, {}, repo_root)

    assert field(result, "hit") is False
    assert field(result, "reason") == "environment unavailable"
    assert field(result, "environment_error") == REASON
    assert field(result, "verification_report") == verification_report()
    assert field(result, "license_scan") == license_scan()
    assert field(result, "secret_scan") == secret_scan()


def test_code_differs_wins_over_environment_unavailable(tmp_path):
    repo_root = build_repo(tmp_path / "repo")
    write(repo_root / "gen" / "foo" / "foo.py", "x = 1\n")

    result = provenance_checker.check_provenance("comp-foo", H, {}, repo_root)

    assert field(result, "hit") is False
    assert field(result, "reason") == "code differs"
    assert field(result, "environment_error") is None
    assert field(result, "verification_report") is None
    assert field(result, "code_changes") == ["gen/foo/foo.py"]


def test_records_differ_wins_over_environment_unavailable(tmp_path):
    repo_root = build_repo(tmp_path / "repo")
    (repo_root / "verification" / "foo" / ".provenance.json").unlink()

    result = provenance_checker.check_provenance("comp-foo", H, {}, repo_root)

    assert field(result, "hit") is False
    assert field(result, "reason") == "records differ"
    assert field(result, "environment_error") is None