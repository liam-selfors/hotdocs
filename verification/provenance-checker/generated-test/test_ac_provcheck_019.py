# hotdocs-criterion: sha256:ff679e5d74c388275c1a8723df6c176eefd2614d45537404f95b0563229af24b
import hashlib
import json
from pathlib import Path

import provenance_checker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def sha_of(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


PK = "sha256:" + "a" * 64


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def python_adapter_source():
    provision_value = {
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
        "    return " + repr(provision_value) + "\n"
        "\n"
        "def layout_errors(asset_file):\n"
        "    return []\n"
        "\n"
        "def surface(asset_file):\n"
        "    return {'names': []}\n"
        "\n"
        "def strength_sites(asset_file):\n"
        "    return []\n"
        "\n"
        "def apply_site(asset_file, site):\n"
        "    return None\n"
    )


def fake_adapter_source():
    provision_value = {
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
        "    return " + repr(provision_value) + "\n"
        "\n"
        "def layout_errors(asset_file):\n"
        "    return []\n"
        "\n"
        "def surface(asset_file):\n"
        "    return {'names': []}\n"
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
    write(repo_root / "gen" / "kind-python" / "kind_python.py", python_adapter_source())
    write(repo_root / "gen" / "kind-fake" / "kind_fake.py", fake_adapter_source())
    write(
        repo_root / "specs" / "architecture" / "asset-kind-fake.md",
        "# Fake asset kind\n\nA fixed definition for tests.\n",
    )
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
        "# Foo\n",
    )

    pa = sha_of(repo_root / "gen" / "kind-python" / "kind_python.py")
    d = sha_of(repo_root / "specs" / "architecture" / "asset-kind-fake.md")
    a = sha_of(repo_root / "gen" / "kind-fake" / "kind_fake.py")
    p_entry = {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": pa,
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
    }
    fake_entry = {
        "kind": "fake",
        "path": "static/a.fake",
        "definition_sha256": d,
        "adapter_sha256": a,
        "versions": {"fakec": "2.0.0"},
        "lockfile_sha256": None,
    }
    assets_e = [p_entry, fake_entry]

    manifest = {
        "spec_bundle_hash": "H",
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
        "gate_versions": {"verifier": "v@1", "compiler": "c@1", "generator": "g@1"},
        "provenance_hit": False,
        "generated_at": "2026-01-01T00:00:00Z",
        "verification_run_id": "foo-attempt-1",
        "verification_report": verification_report(),
        "license_scan": license_scan(),
        "secret_scan": secret_scan(),
        "assets": assets_e,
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


def test_non_generator_gate_differences_are_gates_differ(tmp_path):
    repo_root = build_repo(tmp_path / "repo")

    first = provenance_checker.check_provenance(
        "comp-foo",
        "H",
        {"verifier": "v@2", "compiler": "c@1", "generator": "g@1"},
        repo_root,
    )
    assert field(first, "hit") is False
    assert field(first, "reason") == "gates differ"

    second = provenance_checker.check_provenance(
        "comp-foo",
        "H",
        {"verifier": "v@2", "compiler": "c@2", "generator": "g@1"},
        repo_root,
    )
    assert field(second, "hit") is False
    assert field(second, "reason") == "gates differ"


def test_generator_difference_keeps_gate_versions_differ(tmp_path):
    repo_root = build_repo(tmp_path / "repo")

    result = provenance_checker.check_provenance(
        "comp-foo",
        "H",
        {"verifier": "v@2", "compiler": "c@1", "generator": "g@2"},
        repo_root,
    )
    assert field(result, "hit") is False
    assert field(result, "reason") == "gate_versions differ"