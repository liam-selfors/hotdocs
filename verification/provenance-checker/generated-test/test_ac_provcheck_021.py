# hotdocs-criterion: sha256:30fd25712bb3c321f0616311af371b479356bb4ff591a5df349be6c540c14e22
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import provenance_checker


TEST_REL = "verification/foo/generated-test/test_ac_foo_001.py"
CODE_REL = "gen/foo/foo.py"
PK = "sha256:" + "a" * 64


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def load_module(path, module_name):
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def load_provenance_writer():
    gen = next(p for p in Path(provenance_checker.__file__).resolve().parents if p.name == "gen")
    base = gen / "provenance-writer"
    path = base / "provenance_writer.py"
    if not path.is_file():
        path = base / "provenance_writer" / "__init__.py"
    return load_module(path, "provenance_writer")


def sha(data):
    return "sha256:" + hashlib.sha256(data).hexdigest()


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def python_adapter_source():
    return (
        "KIND = " + repr("python") + "\n"
        "\n"
        "\n"
        "def guidance():\n"
        "    return " + repr({"generator": "", "test_author": ""}) + "\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return " + repr({
            "ok": True,
            "reason": "",
            "versions": {"python": "3.12.4", "packages": PK},
            "lockfile_sha256": None,
            "interpreter": "/fake/python",
        }) + "\n"
    )


def V():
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


def L():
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


def S():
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


def make_manifest(assets, code_files):
    return {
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
        "gate_versions": {},
        "provenance_hit": False,
        "generated_at": "2026-01-01T00:00:00Z",
        "verification_run_id": "foo-attempt-1",
        "verification_report": V(),
        "license_scan": L(),
        "secret_scan": S(),
        "assets": assets,
        "drivers": [],
        "code_files": code_files,
        "depends_on": [],
        "indirect_code": None,
        "testing_hash": None,
    }


def write_both(repo_root, manifest):
    data = json.dumps(manifest, indent=2)
    write(repo_root / "gen" / "foo" / ".provenance.json", data)
    write(repo_root / "verification" / "foo" / ".provenance.json", data)


def build(repo_root):
    repo_root.mkdir(parents=True, exist_ok=True)
    adapter = repo_root / "gen" / "kind-python" / "kind_python.py"
    write(adapter, python_adapter_source())
    write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Foo\n",
    )
    write(repo_root / CODE_REL, "x = 1\n")
    write(repo_root / TEST_REL, "def test(): assert f()\n")

    P = {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": sha(adapter.read_bytes()),
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
    }
    writer = load_provenance_writer()
    code_files = dict(writer.code_files("comp-foo", repo_root))
    manifest = make_manifest([P], code_files)
    write_both(repo_root, manifest)
    return manifest


def check(repo_root, spec_bundle_hash="H"):
    return provenance_checker.check_provenance("comp-foo", spec_bundle_hash, {}, repo_root)


def test_unchanged_files_hit(tmp_path):
    repo_root = tmp_path / "repo"
    build(repo_root)
    result = check(repo_root)
    assert field(result, "hit") is True
    assert field(result, "code_changes") == []


def test_changed_test_then_changed_code(tmp_path):
    repo_root = tmp_path / "repo"
    build(repo_root)

    (repo_root / TEST_REL).write_text("def test(): assert True\n")
    result = check(repo_root)
    assert field(result, "hit") is False
    assert field(result, "reason") == "tests differ"
    assert field(result, "code_changes") == [TEST_REL]

    with open(repo_root / CODE_REL, "a") as f:
        f.write("y = 2\n")
    result = check(repo_root)
    assert field(result, "hit") is False
    assert field(result, "reason") == "code differs"
    assert field(result, "code_changes") == [CODE_REL, TEST_REL]


def test_record_copies_differ(tmp_path):
    repo_root = tmp_path / "repo"
    manifest = build(repo_root)
    other = dict(manifest)
    other["verification_run_id"] = "bar-attempt-1"
    write(repo_root / "verification" / "foo" / ".provenance.json", json.dumps(other, indent=2))
    result = check(repo_root)
    assert field(result, "hit") is False
    assert field(result, "reason") == "records differ"
    assert field(result, "code_changes") == []


def test_manifest_without_code_files(tmp_path):
    repo_root = tmp_path / "repo"
    manifest = build(repo_root)
    old = dict(manifest)
    del old["code_files"]
    write_both(repo_root, old)
    result = check(repo_root)
    assert field(result, "hit") is False
    assert field(result, "reason") == "hash formula differs"
    assert field(result, "code_changes") == []


def test_spec_hash_differs_still_lists_code_changes(tmp_path):
    repo_root = tmp_path / "repo"
    build(repo_root)
    (repo_root / TEST_REL).write_text("def test(): assert True\n")
    result = check(repo_root, "OTHER")
    assert field(result, "hit") is False
    assert field(result, "reason") == "spec_bundle_hash differs"
    assert field(result, "code_changes") == [TEST_REL]