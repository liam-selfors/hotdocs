# hotdocs-criterion: sha256:d4ba3b744f46ad51227a33b22e387896cb8b04d91eb7d44efd1b4aa84d379ae5
import copy
import hashlib
import json
import os
from pathlib import Path

import pytest

import provenance_checker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


OWNERS = ["pipeline-team", "alice"]
SOURCE_PATH = "pipeline/foo/"
VERIFIER_VERSION = "verifier-orchestrator@2.0.0"
WRITTEN_AT = "2026-11-02T00:00:00Z"


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _fake_python_adapter_source():
    pk = "sha256:" + "a" * 64
    return (
        "KIND = " + repr("python") + "\n"
        "\n"
        "def guidance():\n"
        "    return " + repr({"generator": "", "test_author": ""}) + "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return " + repr({
            "ok": True,
            "reason": "",
            "versions": {"python": "3.12.4", "packages": pk},
            "lockfile_sha256": None,
            "interpreter": "/fake/python",
        }) + "\n"
    )


def _fake_verifier_source():
    return (
        "GATE_VERSION = " + repr(VERIFIER_VERSION) + "\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    raise RuntimeError(" + repr("verify must not be called") + ")\n"
    )


def _component_md(sealed):
    lines = [
        "---",
        "id: comp-foo",
        "title: Foo",
        "status: draft",
        "owners: [pipeline-team, alice]",
        "depends_on: []",
    ]
    if sealed:
        lines.append("sealed: true")
        lines.append("source_path: " + SOURCE_PATH)
    lines.append("---")
    lines.append("")
    lines.append("# Foo")
    lines.append("")
    lines.append("## Purpose")
    lines.append("")
    lines.append("A fixture component.")
    lines.append("")
    return "\n".join(lines)


def _build_repo(repo_root, sealed=True):
    _write(repo_root / "gen" / "kind-python" / "kind_python.py", _fake_python_adapter_source())
    _write(
        repo_root / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py",
        _fake_verifier_source(),
    )
    _write(repo_root / "specs" / "components" / "foo" / "component.md", _component_md(sealed))
    _write(
        repo_root / "pipeline" / "foo" / "foo.py",
        "def foo():\n    return " + repr("foo") + "\n",
    )


def _valid_manifest(source_hash):
    return {
        "kind": "sealed-provenance",
        "version": 1,
        "component_id": "comp-foo",
        "owners": list(OWNERS),
        "source_path": SOURCE_PATH,
        "source_hash": source_hash,
        "verifier_version": VERIFIER_VERSION,
        "characterization": {"overall": "pass", "criteria_passed": 2, "criteria_total": 2},
        "written_at": WRITTEN_AT,
    }


def _manifest_path(repo_root):
    return repo_root / "pipeline" / "foo" / ".sealed-provenance.json"


def _write_manifest(repo_root, manifest):
    path = _manifest_path(repo_root)
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(manifest, str):
        path.write_text(manifest, encoding="utf-8")
    else:
        path.write_text(json.dumps(manifest), encoding="utf-8")


def _snapshot(repo_root):
    files = {}
    dirs = set()
    for dirpath, dirnames, filenames in os.walk(repo_root):
        dirnames[:] = [d for d in dirnames if d != "__pycache__"]
        rel_dir = os.path.relpath(dirpath, repo_root)
        dirs.add(rel_dir)
        for name in filenames:
            full = os.path.join(dirpath, name)
            with open(full, "rb") as fh:
                files[os.path.relpath(full, repo_root)] = fh.read()
    return files, dirs


def _current_source_hash(repo_root):
    key = provenance_checker.current_sealed_key("comp-foo", repo_root)
    assert key is not None
    return field(key, "source_hash")


def _run(repo_root):
    before = _snapshot(repo_root)
    result = provenance_checker.check_sealed_provenance("comp-foo", repo_root)
    after = _snapshot(repo_root)
    assert before[0] == after[0], "files under repo_root were created, changed, or removed"
    assert before[1] == after[1], "directories under repo_root were created or removed"
    return result


def _assert_miss(result, reason, sealed=True):
    assert field(result, "reason") == reason
    assert field(result, "hit") is False
    assert field(result, "sealed") is sealed
    assert field(result, "verification_report") is None
    assert field(result, "owners") is None
    assert field(result, "source_hash") is None
    assert field(result, "written_at") is None
    assert field(result, "license_scan") is None
    assert field(result, "secret_scan") is None


def test_valid_current_manifest_hits(tmp_path):
    repo_root = tmp_path / "repo"
    _build_repo(repo_root)
    source_hash = _current_source_hash(repo_root)
    _write_manifest(repo_root, _valid_manifest(source_hash))

    result = _run(repo_root)

    assert field(result, "hit") is True
    assert field(result, "reason") is None
    assert field(result, "sealed") is True
    assert field(result, "verification_report") == {"overall": "pass"}
    assert field(result, "owners") == OWNERS
    assert field(result, "written_at") == WRITTEN_AT
    assert field(result, "license_scan") is None
    assert field(result, "secret_scan") is None


def test_manifest_missing(tmp_path):
    repo_root = tmp_path / "repo"
    _build_repo(repo_root)
    assert not _manifest_path(repo_root).exists()

    result = _run(repo_root)

    _assert_miss(result, "manifest_missing")


def _not_json(m):
    return "{not json at all"


def _extra_key(m):
    m["extra"] = 1
    return m


def _lacks_key(m):
    del m["written_at"]
    return m


def _version_true(m):
    m["version"] = True
    return m


def _short_hash(m):
    m["source_hash"] = "sha256:abc"
    return m


def _owner_upper(m):
    m["owners"] = ["pipeline-team", "Alice"]
    return m


def _pass_partial(m):
    m["characterization"] = {"overall": "pass", "criteria_passed": 1, "criteria_total": 2}
    return m


@pytest.mark.parametrize(
    "mutate",
    [_not_json, _extra_key, _lacks_key, _version_true, _short_hash, _owner_upper, _pass_partial],
    ids=["not-json", "extra-key", "lacks-key", "version-true", "short-hash", "owner-Alice", "pass-1-of-2"],
)
def test_manifest_invalid(tmp_path, mutate):
    repo_root = tmp_path / "repo"
    _build_repo(repo_root)
    source_hash = _current_source_hash(repo_root)
    _write_manifest(repo_root, mutate(copy.deepcopy(_valid_manifest(source_hash))))

    result = _run(repo_root)

    _assert_miss(result, "manifest_invalid")


def _other_component(m):
    m["component_id"] = "comp-bar"
    return m


def _other_source_path(m):
    m["source_path"] = "pipeline/other/"
    return m


@pytest.mark.parametrize(
    "mutate", [_other_component, _other_source_path], ids=["component-id", "source-path"]
)
def test_component_mismatch(tmp_path, mutate):
    repo_root = tmp_path / "repo"
    _build_repo(repo_root)
    source_hash = _current_source_hash(repo_root)
    _write_manifest(repo_root, mutate(copy.deepcopy(_valid_manifest(source_hash))))

    result = _run(repo_root)

    _assert_miss(result, "component_mismatch")


def test_source_changed(tmp_path):
    repo_root = tmp_path / "repo"
    _build_repo(repo_root)
    source_hash = _current_source_hash(repo_root)
    other_hash = "sha256:" + hashlib.sha256(b"different content entirely").hexdigest()
    assert other_hash != source_hash
    manifest = _valid_manifest(source_hash)
    manifest["source_hash"] = other_hash
    _write_manifest(repo_root, manifest)

    result = _run(repo_root)

    _assert_miss(result, "source_changed")


@pytest.mark.parametrize(
    "owners", [["pipeline-team"], ["alice", "pipeline-team"]], ids=["subset", "reordered"]
)
def test_owners_changed(tmp_path, owners):
    repo_root = tmp_path / "repo"
    _build_repo(repo_root)
    source_hash = _current_source_hash(repo_root)
    manifest = _valid_manifest(source_hash)
    manifest["owners"] = owners
    _write_manifest(repo_root, manifest)

    result = _run(repo_root)

    _assert_miss(result, "owners_changed")


def test_verifier_changed(tmp_path):
    repo_root = tmp_path / "repo"
    _build_repo(repo_root)
    source_hash = _current_source_hash(repo_root)
    manifest = _valid_manifest(source_hash)
    manifest["verifier_version"] = "verifier-orchestrator@1.0.0"
    _write_manifest(repo_root, manifest)

    result = _run(repo_root)

    _assert_miss(result, "verifier_changed")


def test_characterization_failed(tmp_path):
    repo_root = tmp_path / "repo"
    _build_repo(repo_root)
    source_hash = _current_source_hash(repo_root)
    manifest = _valid_manifest(source_hash)
    manifest["characterization"] = {"overall": "fail", "criteria_passed": 1, "criteria_total": 2}
    _write_manifest(repo_root, manifest)

    result = _run(repo_root)

    _assert_miss(result, "characterization_failed")


def test_not_sealed(tmp_path):
    repo_root = tmp_path / "repo"
    _build_repo(repo_root, sealed=False)
    assert provenance_checker.current_sealed_key("comp-foo", repo_root) is None
    # A manifest lying at the would-be source path must not matter.
    _write_manifest(repo_root, _valid_manifest("sha256:" + "0" * 64))

    result = _run(repo_root)

    _assert_miss(result, "not_sealed", sealed=False)