# hotdocs-criterion: sha256:e56ba9ec1d91723540bf76122ac637459d94e044e9bcc1efad5e9cc492c885b1
import hashlib
import json
from pathlib import Path

import pytest

import provenance_checker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


PK = "sha256:" + "a" * 64
OWNERS = ["pipeline-team", "alice"]
SOURCE_PATH = "pipeline/foo/"
VERIFIER_VERSION = "verifier-orchestrator@2.0.0"
WRITTEN_AT = "2026-11-02T00:00:00Z"


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _python_adapter_source():
    provision_result = {
        "ok": True,
        "reason": "",
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
        "interpreter": "/fake/python",
    }
    guidance = {"generator": "", "test_author": ""}
    return (
        "KIND = " + repr("python") + "\n"
        "\n"
        "def guidance():\n"
        "    return " + repr(guidance) + "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return " + repr(provision_result) + "\n"
    )


def _verifier_source():
    return "GATE_VERSION = " + repr(VERIFIER_VERSION) + "\n"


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


def _build(repo_root, sealed=True):
    _write(repo_root / "gen" / "kind-python" / "kind_python.py", _python_adapter_source())
    _write(
        repo_root / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py",
        _verifier_source(),
    )
    _write(repo_root / "specs" / "components" / "foo" / "component.md", _component_md(sealed))
    _write(repo_root / "pipeline" / "foo" / "foo.py", "def foo():\n    return 1\n")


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
    _write(_manifest_path(repo_root), json.dumps(manifest, indent=2))


def _snapshot(repo_root):
    snap = {}
    for p in sorted(repo_root.rglob("*")):
        rel = p.relative_to(repo_root)
        if "__pycache__" in rel.parts:
            continue
        if p.is_file():
            snap[rel.as_posix()] = ("file", p.read_bytes())
        elif p.is_dir():
            snap[rel.as_posix()] = ("dir", None)
    return snap


def _current_source_hash(repo_root):
    key = provenance_checker.current_sealed_key("comp-foo", repo_root)
    assert key is not None
    return field(key, "source_hash")


def _call_readonly(repo_root):
    before = _snapshot(repo_root)
    result = provenance_checker.check_sealed_provenance("comp-foo", repo_root)
    after = _snapshot(repo_root)
    assert before == after, "check_sealed_provenance changed files under repo_root"
    return result


def _assert_miss(result, reason, sealed=True):
    assert field(result, "reason") == reason
    assert field(result, "hit") is False
    assert field(result, "sealed") is sealed


def test_valid_current_manifest_hits(tmp_path):
    repo_root = tmp_path / "repo"
    _build(repo_root)
    source_hash = _current_source_hash(repo_root)
    manifest = _valid_manifest(source_hash)
    _write_manifest(repo_root, manifest)

    result = _call_readonly(repo_root)

    assert field(result, "hit") is True
    assert field(result, "reason") is None
    assert field(result, "sealed") is True
    assert field(result, "verification_report") == {"overall": "pass"}
    assert field(result, "owners") == manifest["owners"]
    assert field(result, "written_at") == manifest["written_at"]
    assert field(result, "license_scan") is None
    assert field(result, "secret_scan") is None


def test_no_manifest_is_manifest_missing(tmp_path):
    repo_root = tmp_path / "repo"
    _build(repo_root)
    assert not _manifest_path(repo_root).exists()

    result = _call_readonly(repo_root)

    _assert_miss(result, "manifest_missing")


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


def _upper_owner(m):
    m["owners"] = ["pipeline-team", "Alice"]
    return m


def _pass_partial(m):
    m["characterization"] = {"overall": "pass", "criteria_passed": 1, "criteria_total": 2}
    return m


@pytest.mark.parametrize(
    "mutate",
    [None, _extra_key, _lacks_key, _version_true, _short_hash, _upper_owner, _pass_partial],
    ids=["not-json", "extra-key", "lacks-key", "version-true", "short-hash", "owner-Alice", "pass-1-of-2"],
)
def test_invalid_manifest(tmp_path, mutate):
    repo_root = tmp_path / "repo"
    _build(repo_root)
    source_hash = _current_source_hash(repo_root)
    if mutate is None:
        _write(_manifest_path(repo_root), "this is not json {")
    else:
        _write_manifest(repo_root, mutate(_valid_manifest(source_hash)))

    result = _call_readonly(repo_root)

    _assert_miss(result, "manifest_invalid")
    assert field(result, "owners") is None
    assert field(result, "verification_report") is None


def _other_component(m):
    m["component_id"] = "comp-bar"
    return m


def _other_source_path(m):
    m["source_path"] = "pipeline/other/"
    return m


@pytest.mark.parametrize(
    "mutate", [_other_component, _other_source_path], ids=["comp-bar", "pipeline-other"]
)
def test_component_mismatch(tmp_path, mutate):
    repo_root = tmp_path / "repo"
    _build(repo_root)
    source_hash = _current_source_hash(repo_root)
    _write_manifest(repo_root, mutate(_valid_manifest(source_hash)))

    result = _call_readonly(repo_root)

    _assert_miss(result, "component_mismatch")


def test_source_changed(tmp_path):
    repo_root = tmp_path / "repo"
    _build(repo_root)
    current = _current_source_hash(repo_root)
    other = "sha256:" + hashlib.sha256(b"different content entirely\n").hexdigest()
    assert other != current
    _write_manifest(repo_root, _valid_manifest(other))

    result = _call_readonly(repo_root)

    _assert_miss(result, "source_changed")


@pytest.mark.parametrize(
    "owners", [["pipeline-team"], ["alice", "pipeline-team"]], ids=["subset", "reordered"]
)
def test_owners_changed(tmp_path, owners):
    repo_root = tmp_path / "repo"
    _build(repo_root)
    source_hash = _current_source_hash(repo_root)
    manifest = _valid_manifest(source_hash)
    manifest["owners"] = owners
    _write_manifest(repo_root, manifest)

    result = _call_readonly(repo_root)

    _assert_miss(result, "owners_changed")


def test_verifier_changed(tmp_path):
    repo_root = tmp_path / "repo"
    _build(repo_root)
    source_hash = _current_source_hash(repo_root)
    manifest = _valid_manifest(source_hash)
    manifest["verifier_version"] = "verifier-orchestrator@1.0.0"
    _write_manifest(repo_root, manifest)

    result = _call_readonly(repo_root)

    _assert_miss(result, "verifier_changed")


def test_characterization_failed(tmp_path):
    repo_root = tmp_path / "repo"
    _build(repo_root)
    source_hash = _current_source_hash(repo_root)
    manifest = _valid_manifest(source_hash)
    manifest["characterization"] = {"overall": "fail", "criteria_passed": 1, "criteria_total": 2}
    _write_manifest(repo_root, manifest)

    result = _call_readonly(repo_root)

    _assert_miss(result, "characterization_failed")
    assert field(result, "verification_report") is None
    assert field(result, "owners") is None
    assert field(result, "source_hash") is None
    assert field(result, "written_at") is None


def test_not_sealed(tmp_path):
    repo_root = tmp_path / "repo"
    _build(repo_root, sealed=False)
    _write_manifest(
        repo_root,
        _valid_manifest("sha256:" + hashlib.sha256(b"x").hexdigest()),
    )

    result = _call_readonly(repo_root)

    assert field(result, "reason") == "not_sealed"
    assert field(result, "hit") is False
    assert field(result, "sealed") is False