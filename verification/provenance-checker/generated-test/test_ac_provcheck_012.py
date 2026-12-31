# hotdocs-criterion: sha256:8c86a8cbecb3af253600069c4461530b31aa0d15e81fddc141c70388328496c3
import hashlib
import json
import os
from pathlib import Path

import pytest

import provenance_checker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


VALID_OWNERS = ["pipeline-team", "alice"]
WRITTEN_AT = "2026-11-02T00:00:00Z"


def write_component_md(repo_root, sealed=True):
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
    lines.append("source_path: pipeline/foo/")
    lines.append("---")
    lines.append("")
    lines.append("# Foo")
    lines.append("")
    path = repo_root / "specs" / "components" / "foo" / "component.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")


def build_fixture(repo_root, sealed=True):
    write_component_md(repo_root, sealed=sealed)
    a = repo_root / "pipeline" / "foo" / "a.py"
    a.parent.mkdir(parents=True, exist_ok=True)
    a.write_text("A=1\n", encoding="utf-8")
    b = repo_root / "pipeline" / "foo" / "sub" / "b.py"
    b.parent.mkdir(parents=True, exist_ok=True)
    b.write_text("B=2\n", encoding="utf-8")
    vo = repo_root / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py"
    vo.parent.mkdir(parents=True, exist_ok=True)
    vo.write_text(
        "GATE_VERSION = " + repr("verifier-orchestrator@2.0.0") + "\n",
        encoding="utf-8",
    )
    kp = repo_root / "gen" / "kind-python" / "kind_python.py"
    kp.parent.mkdir(parents=True, exist_ok=True)
    pk = "sha256:" + "a" * 64
    kp.write_text(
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
        }) + "\n",
        encoding="utf-8",
    )


def current_hash(repo_root):
    key = provenance_checker.current_sealed_key("comp-foo", repo_root)
    assert key is not None
    return field(key, "source_hash")


def valid_manifest(source_hash):
    return {
        "kind": "sealed-provenance",
        "version": 1,
        "component_id": "comp-foo",
        "owners": list(VALID_OWNERS),
        "source_path": "pipeline/foo/",
        "source_hash": source_hash,
        "verifier_version": "verifier-orchestrator@2.0.0",
        "characterization": {"overall": "pass", "criteria_passed": 2, "criteria_total": 2},
        "written_at": WRITTEN_AT,
    }


def manifest_path(repo_root):
    return repo_root / "pipeline" / "foo" / ".sealed-provenance.json"


def write_manifest(repo_root, manifest):
    if isinstance(manifest, str):
        manifest_path(repo_root).write_text(manifest, encoding="utf-8")
    else:
        manifest_path(repo_root).write_text(json.dumps(manifest), encoding="utf-8")


def snapshot(repo_root):
    result = {}
    for dirpath, dirnames, filenames in os.walk(repo_root):
        dirnames[:] = [d for d in dirnames if d != "__pycache__"]
        for d in dirnames:
            result[os.path.relpath(os.path.join(dirpath, d), repo_root) + "/"] = None
        for f in filenames:
            full = os.path.join(dirpath, f)
            with open(full, "rb") as fh:
                result[os.path.relpath(full, repo_root)] = fh.read()
    return result


def run_check(repo_root):
    before = snapshot(repo_root)
    result = provenance_checker.check_sealed_provenance("comp-foo", repo_root)
    after = snapshot(repo_root)
    assert before == after, "check_sealed_provenance changed files under repo_root"
    return result


def test_valid_current_manifest_hits(tmp_path):
    repo_root = tmp_path
    build_fixture(repo_root)
    sh = current_hash(repo_root)
    write_manifest(repo_root, valid_manifest(sh))
    result = run_check(repo_root)
    assert field(result, "hit") is True
    assert field(result, "reason") is None
    assert field(result, "sealed") is True
    assert field(result, "verification_report") == {"overall": "pass"}
    assert field(result, "owners") == VALID_OWNERS
    assert field(result, "written_at") == WRITTEN_AT
    assert field(result, "source_hash") == sh
    assert field(result, "license_scan") is None
    assert field(result, "secret_scan") is None


def test_manifest_missing(tmp_path):
    repo_root = tmp_path
    build_fixture(repo_root)
    result = run_check(repo_root)
    assert field(result, "reason") == "manifest_missing"
    assert field(result, "hit") is False


def _not_json(m):
    return "{not json"


def _extra_key(m):
    m["extra"] = "x"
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
    ids=["not_json", "extra_key", "lacks_key", "version_true", "short_hash", "owner_upper", "pass_partial"],
)
def test_manifest_invalid(tmp_path, mutate):
    repo_root = tmp_path
    build_fixture(repo_root)
    sh = current_hash(repo_root)
    write_manifest(repo_root, mutate(valid_manifest(sh)))
    result = run_check(repo_root)
    assert field(result, "reason") == "manifest_invalid"
    assert field(result, "hit") is False
    assert field(result, "owners") is None
    assert field(result, "verification_report") is None


@pytest.mark.parametrize(
    "key,value",
    [("component_id", "comp-bar"), ("source_path", "pipeline/other/")],
)
def test_component_mismatch(tmp_path, key, value):
    repo_root = tmp_path
    build_fixture(repo_root)
    m = valid_manifest(current_hash(repo_root))
    m[key] = value
    write_manifest(repo_root, m)
    result = run_check(repo_root)
    assert field(result, "reason") == "component_mismatch"
    assert field(result, "hit") is False


def test_source_changed(tmp_path):
    repo_root = tmp_path
    build_fixture(repo_root)
    sh = current_hash(repo_root)
    other = "sha256:" + hashlib.sha256(b"different content\n").hexdigest()
    assert other != sh
    m = valid_manifest(sh)
    m["source_hash"] = other
    write_manifest(repo_root, m)
    result = run_check(repo_root)
    assert field(result, "reason") == "source_changed"
    assert field(result, "hit") is False


@pytest.mark.parametrize(
    "owners",
    [["pipeline-team"], ["alice", "pipeline-team"]],
    ids=["only_pipeline_team", "other_order"],
)
def test_owners_changed(tmp_path, owners):
    repo_root = tmp_path
    build_fixture(repo_root)
    m = valid_manifest(current_hash(repo_root))
    m["owners"] = owners
    write_manifest(repo_root, m)
    result = run_check(repo_root)
    assert field(result, "reason") == "owners_changed"
    assert field(result, "hit") is False


def test_verifier_changed(tmp_path):
    repo_root = tmp_path
    build_fixture(repo_root)
    m = valid_manifest(current_hash(repo_root))
    m["verifier_version"] = "verifier-orchestrator@1.0.0"
    write_manifest(repo_root, m)
    result = run_check(repo_root)
    assert field(result, "reason") == "verifier_changed"
    assert field(result, "hit") is False


def test_characterization_failed(tmp_path):
    repo_root = tmp_path
    build_fixture(repo_root)
    m = valid_manifest(current_hash(repo_root))
    m["characterization"] = {"overall": "fail", "criteria_passed": 1, "criteria_total": 2}
    write_manifest(repo_root, m)
    result = run_check(repo_root)
    assert field(result, "reason") == "characterization_failed"
    assert field(result, "hit") is False
    assert field(result, "verification_report") is None
    assert field(result, "owners") is None
    assert field(result, "source_hash") is None
    assert field(result, "written_at") is None


def test_not_sealed(tmp_path):
    repo_root = tmp_path
    build_fixture(repo_root)
    sh = current_hash(repo_root)
    write_manifest(repo_root, valid_manifest(sh))
    write_component_md(repo_root, sealed=False)
    assert provenance_checker.current_sealed_key("comp-foo", repo_root) is None
    result = run_check(repo_root)
    assert field(result, "reason") == "not_sealed"
    assert field(result, "hit") is False
    assert field(result, "sealed") is False