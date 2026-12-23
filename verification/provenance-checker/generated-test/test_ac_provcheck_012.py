# hotdocs-criterion: sha256:1b4458947419fba45e0bdcfa439cfc9d8a5e61491f2a230dfc48267f42429d4e
import hashlib
import json
from pathlib import Path

import pytest

import provenance_checker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


OWNERS = ["pipeline-team", "alice"]
WRITTEN_AT = "2026-11-02T00:00:00Z"


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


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
        lines.append("source_path: pipeline/foo/")
    lines.append("---")
    lines.append("")
    lines.append("# Foo")
    lines.append("")
    lines.append("## Purpose")
    lines.append("")
    lines.append("A fixture component.")
    lines.append("")
    return "\n".join(lines)


def _kind_python_source():
    provision_result = {
        "ok": True,
        "reason": "",
        "versions": {"python": "3.12.4", "packages": "sha256:" + "a" * 64},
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


def _verifier_source():
    report = {
        "component_id": "comp-foo",
        "criteria": [],
        "requirement_results": {},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": None,
        "mutation_error": None,
        "mutation_threshold": None,
        "mutation_mutants": None,
        "mutation_killed": None,
        "mutation_survivors": [],
        "assets": [],
        "drivers": [],
        "overall": "pass",
    }
    return (
        "GATE_VERSION = " + repr("verifier-orchestrator@2.0.0") + "\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    report = dict(" + repr(report) + ")\n"
        "    report['component_id'] = component_id\n"
        "    return report\n"
    )


def make_repo(root, sealed=True):
    root.mkdir(parents=True, exist_ok=True)
    _write(root / "specs" / "components" / "foo" / "component.md", _component_md(sealed))
    _write(root / "pipeline" / "foo" / "foo.py", "X = 1\n")
    _write(root / "gen" / "kind-python" / "kind_python.py", _kind_python_source())
    _write(root / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py", _verifier_source())
    return root


def valid_manifest(source_hash):
    return {
        "kind": "sealed-provenance",
        "version": 1,
        "component_id": "comp-foo",
        "owners": list(OWNERS),
        "source_path": "pipeline/foo/",
        "source_hash": source_hash,
        "verifier_version": "verifier-orchestrator@2.0.0",
        "characterization": {"overall": "pass", "criteria_passed": 2, "criteria_total": 2},
        "written_at": WRITTEN_AT,
    }


def manifest_path(root):
    return root / "pipeline" / "foo" / ".sealed-provenance.json"


def write_manifest(root, manifest):
    if isinstance(manifest, str):
        text = manifest
    else:
        text = json.dumps(manifest, indent=2)
    _write(manifest_path(root), text)


def current_hash(root):
    key = provenance_checker.current_sealed_key("comp-foo", root)
    assert key is not None
    return field(key, "source_hash")


def snapshot(root):
    result = {}
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root)
        if "__pycache__" in rel.parts:
            continue
        if p.is_file():
            result[rel.as_posix()] = p.read_bytes()
        elif p.is_dir():
            result[rel.as_posix() + "/"] = None
    return result


def run_check(root):
    before = snapshot(root)
    result = provenance_checker.check_sealed_provenance("comp-foo", root)
    after = snapshot(root)
    assert before == after, "check_sealed_provenance changed files under repo_root"
    return result


def assert_miss(result, reason, sealed=True):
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
    root = make_repo(tmp_path / "repo")
    h = current_hash(root)
    write_manifest(root, valid_manifest(h))
    result = run_check(root)
    assert field(result, "hit") is True
    assert field(result, "reason") is None
    assert field(result, "sealed") is True
    assert field(result, "verification_report") == {"overall": "pass"}
    assert field(result, "owners") == OWNERS
    assert field(result, "written_at") == WRITTEN_AT
    assert field(result, "source_hash") == h
    assert field(result, "license_scan") is None
    assert field(result, "secret_scan") is None


def test_manifest_missing(tmp_path):
    root = make_repo(tmp_path / "repo")
    current_hash(root)
    assert not manifest_path(root).exists()
    result = run_check(root)
    assert_miss(result, "manifest_missing")


def _invalid_variants(h):
    variants = []
    variants.append(("not_json", "{this is not json"))

    m = valid_manifest(h)
    m["extra"] = "x"
    variants.append(("extra_key", m))

    m = valid_manifest(h)
    del m["written_at"]
    variants.append(("missing_key", m))

    m = valid_manifest(h)
    m["version"] = True
    variants.append(("version_true", m))

    m = valid_manifest(h)
    m["source_hash"] = "sha256:abc"
    variants.append(("short_hash", m))

    m = valid_manifest(h)
    m["owners"] = ["pipeline-team", "Alice"]
    variants.append(("owner_uppercase", m))

    m = valid_manifest(h)
    m["characterization"] = {"overall": "pass", "criteria_passed": 1, "criteria_total": 2}
    variants.append(("pass_1_of_2", m))
    return variants


@pytest.mark.parametrize("index", range(7))
def test_manifest_invalid(tmp_path, index):
    root = make_repo(tmp_path / "repo")
    h = current_hash(root)
    name, manifest = _invalid_variants(h)[index]
    write_manifest(root, manifest)
    result = run_check(root)
    assert field(result, "reason") == "manifest_invalid", name
    assert field(result, "hit") is False, name
    assert field(result, "owners") is None, name
    assert field(result, "verification_report") is None, name
    assert_miss(result, "manifest_invalid")


@pytest.mark.parametrize("key,value", [
    ("component_id", "comp-bar"),
    ("source_path", "pipeline/other/"),
])
def test_component_mismatch(tmp_path, key, value):
    root = make_repo(tmp_path / "repo")
    h = current_hash(root)
    m = valid_manifest(h)
    m[key] = value
    write_manifest(root, m)
    result = run_check(root)
    assert_miss(result, "component_mismatch")


def test_source_changed(tmp_path):
    root = make_repo(tmp_path / "repo")
    h = current_hash(root)
    other = "sha256:" + hashlib.sha256(b"different content\n").hexdigest()
    assert other != h
    write_manifest(root, valid_manifest(other))
    result = run_check(root)
    assert_miss(result, "source_changed")


@pytest.mark.parametrize("owners", [
    ["pipeline-team"],
    ["alice", "pipeline-team"],
])
def test_owners_changed(tmp_path, owners):
    root = make_repo(tmp_path / "repo")
    h = current_hash(root)
    m = valid_manifest(h)
    m["owners"] = owners
    write_manifest(root, m)
    result = run_check(root)
    assert_miss(result, "owners_changed")


def test_verifier_changed(tmp_path):
    root = make_repo(tmp_path / "repo")
    h = current_hash(root)
    m = valid_manifest(h)
    m["verifier_version"] = "verifier-orchestrator@1.0.0"
    write_manifest(root, m)
    result = run_check(root)
    assert_miss(result, "verifier_changed")


def test_characterization_failed(tmp_path):
    root = make_repo(tmp_path / "repo")
    h = current_hash(root)
    m = valid_manifest(h)
    m["characterization"] = {"overall": "fail", "criteria_passed": 1, "criteria_total": 2}
    write_manifest(root, m)
    result = run_check(root)
    assert field(result, "reason") == "characterization_failed"
    assert field(result, "hit") is False
    assert field(result, "verification_report") is None
    assert field(result, "owners") is None
    assert field(result, "source_hash") is None
    assert field(result, "written_at") is None
    assert_miss(result, "characterization_failed")


def test_not_sealed(tmp_path):
    root = make_repo(tmp_path / "repo", sealed=False)
    assert provenance_checker.current_sealed_key("comp-foo", root) is None
    write_manifest(root, valid_manifest("sha256:" + "0" * 64))
    result = run_check(root)
    assert_miss(result, "not_sealed", sealed=False)