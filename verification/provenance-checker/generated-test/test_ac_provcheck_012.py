# hotdocs-criterion: sha256:0d2601b1826a16edcfa2cef88c7d2b6dc9ea73ffd0504f341d359d02fc4ffce2
import json
from pathlib import Path

import pytest

import provenance_checker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


VERIFIER_VERSION = "verifier-orchestrator@2.0.0"


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _build_repo(repo_root, sealed=True):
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
    lines.append("A sealed fixture component.")
    lines.append("")
    _write(repo_root / "specs" / "components" / "foo" / "component.md", "\n".join(lines))

    _write(repo_root / "pipeline" / "foo" / "foo.py", "VALUE = 1\n")

    vo_source = (
        "GATE_VERSION = " + repr(VERIFIER_VERSION) + "\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criteria': [],\n"
        "        'requirement_results': {},\n"
        "        'interface_drift': False,\n"
        "        'interface_drift_findings': [],\n"
        "        'mutation_score': None,\n"
        "        'mutation_error': None,\n"
        "        'mutation_threshold': None,\n"
        "        'mutation_mutants': None,\n"
        "        'mutation_killed': None,\n"
        "        'mutation_survivors': [],\n"
        "        'assets': [],\n"
        "        'drivers': [],\n"
        "        'overall': 'pass',\n"
        "    }\n"
    )
    _write(repo_root / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py", vo_source)

    kp_source = (
        "KIND = 'python'\n"
        "\n"
        "def guidance():\n"
        "    return {'generator': '', 'test_author': ''}\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {'ok': True, 'reason': '', 'versions': {'python': '3.12.4', 'packages': "
        + repr("sha256:" + "a" * 64)
        + "}, 'lockfile_sha256': None, 'interpreter': '/fake/python'}\n"
    )
    _write(repo_root / "gen" / "kind-python" / "kind_python.py", kp_source)


def _valid_manifest(source_hash):
    return {
        "kind": "sealed-provenance",
        "version": 1,
        "component_id": "comp-foo",
        "owners": ["pipeline-team", "alice"],
        "source_path": "pipeline/foo/",
        "source_hash": source_hash,
        "verifier_version": VERIFIER_VERSION,
        "characterization": {"overall": "pass", "criteria_passed": 2, "criteria_total": 2},
        "written_at": "2026-11-02T00:00:00Z",
    }


def _manifest_path(repo_root):
    return repo_root / "pipeline" / "foo" / ".sealed-provenance.json"


def _snapshot(repo_root):
    result = {}
    for p in sorted(repo_root.rglob("*")):
        rel = p.relative_to(repo_root)
        if "__pycache__" in rel.parts:
            continue
        if p.is_dir():
            result[rel.as_posix()] = None
        else:
            result[rel.as_posix()] = p.read_bytes()
    return result


def _current_hash(repo_root):
    key = provenance_checker.current_sealed_key("comp-foo", repo_root)
    assert key is not None
    assert field(key, "verifier_version") == VERIFIER_VERSION
    return field(key, "source_hash")


def _check(repo_root):
    before = _snapshot(repo_root)
    result = provenance_checker.check_sealed_provenance("comp-foo", repo_root)
    after = _snapshot(repo_root)
    assert before == after
    return result


def _write_manifest(repo_root, manifest):
    _write(_manifest_path(repo_root), json.dumps(manifest))


def test_valid_current_manifest_hits(tmp_path):
    repo_root = tmp_path / "repo"
    _build_repo(repo_root)
    source_hash = _current_hash(repo_root)
    manifest = _valid_manifest(source_hash)
    _write_manifest(repo_root, manifest)

    result = _check(repo_root)
    assert field(result, "hit") is True
    assert field(result, "reason") is None
    assert field(result, "sealed") is True
    assert field(result, "verification_report") == {"overall": "pass"}
    assert field(result, "owners") == ["pipeline-team", "alice"]
    assert field(result, "written_at") == "2026-11-02T00:00:00Z"
    assert field(result, "source_hash") == source_hash
    assert field(result, "license_scan") is None
    assert field(result, "secret_scan") is None


def test_manifest_missing(tmp_path):
    repo_root = tmp_path / "repo"
    _build_repo(repo_root)
    _current_hash(repo_root)
    assert not _manifest_path(repo_root).exists()

    result = _check(repo_root)
    assert field(result, "reason") == "manifest_missing"
    assert field(result, "hit") is False
    assert field(result, "sealed") is True
    assert field(result, "verification_report") is None
    assert field(result, "owners") is None
    assert field(result, "source_hash") is None
    assert field(result, "written_at") is None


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


def _pass_one_of_two(m):
    m["characterization"] = {"overall": "pass", "criteria_passed": 1, "criteria_total": 2}
    return m


@pytest.mark.parametrize(
    "mutate",
    [None, _extra_key, _lacks_key, _version_true, _short_hash, _owner_upper, _pass_one_of_two],
    ids=["not-json", "extra-key", "lacks-key", "version-true", "short-hash", "owner-Alice", "pass-1-of-2"],
)
def test_manifest_invalid(tmp_path, mutate):
    repo_root = tmp_path / "repo"
    _build_repo(repo_root)
    source_hash = _current_hash(repo_root)
    if mutate is None:
        _write(_manifest_path(repo_root), "this is not JSON {")
    else:
        _write_manifest(repo_root, mutate(_valid_manifest(source_hash)))

    result = _check(repo_root)
    assert field(result, "reason") == "manifest_invalid"
    assert field(result, "hit") is False
    assert field(result, "owners") is None
    assert field(result, "verification_report") is None
    assert field(result, "source_hash") is None
    assert field(result, "written_at") is None


@pytest.mark.parametrize(
    "key,value",
    [("component_id", "comp-bar"), ("source_path", "pipeline/other/")],
)
def test_component_mismatch(tmp_path, key, value):
    repo_root = tmp_path / "repo"
    _build_repo(repo_root)
    manifest = _valid_manifest(_current_hash(repo_root))
    manifest[key] = value
    _write_manifest(repo_root, manifest)

    result = _check(repo_root)
    assert field(result, "reason") == "component_mismatch"
    assert field(result, "hit") is False
    assert field(result, "owners") is None
    assert field(result, "verification_report") is None


def test_source_changed(tmp_path):
    repo_root = tmp_path / "repo"
    _build_repo(repo_root)
    current = _current_hash(repo_root)
    other = "sha256:" + "1" * 64
    if other == current:
        other = "sha256:" + "2" * 64
    _write_manifest(repo_root, _valid_manifest(other))

    result = _check(repo_root)
    assert field(result, "reason") == "source_changed"
    assert field(result, "hit") is False
    assert field(result, "source_hash") is None
    assert field(result, "verification_report") is None


@pytest.mark.parametrize(
    "owners",
    [["pipeline-team"], ["alice", "pipeline-team"]],
    ids=["subset", "reordered"],
)
def test_owners_changed(tmp_path, owners):
    repo_root = tmp_path / "repo"
    _build_repo(repo_root)
    manifest = _valid_manifest(_current_hash(repo_root))
    manifest["owners"] = owners
    _write_manifest(repo_root, manifest)

    result = _check(repo_root)
    assert field(result, "reason") == "owners_changed"
    assert field(result, "hit") is False
    assert field(result, "owners") is None


def test_verifier_changed(tmp_path):
    repo_root = tmp_path / "repo"
    _build_repo(repo_root)
    manifest = _valid_manifest(_current_hash(repo_root))
    manifest["verifier_version"] = "verifier-orchestrator@1.0.0"
    _write_manifest(repo_root, manifest)

    result = _check(repo_root)
    assert field(result, "reason") == "verifier_changed"
    assert field(result, "hit") is False


def test_characterization_failed(tmp_path):
    repo_root = tmp_path / "repo"
    _build_repo(repo_root)
    manifest = _valid_manifest(_current_hash(repo_root))
    manifest["characterization"] = {"overall": "fail", "criteria_passed": 1, "criteria_total": 2}
    _write_manifest(repo_root, manifest)

    result = _check(repo_root)
    assert field(result, "reason") == "characterization_failed"
    assert field(result, "hit") is False
    assert field(result, "sealed") is True
    assert field(result, "verification_report") is None
    assert field(result, "owners") is None
    assert field(result, "source_hash") is None
    assert field(result, "written_at") is None


def test_not_sealed(tmp_path):
    repo_root = tmp_path / "repo"
    _build_repo(repo_root, sealed=False)
    assert provenance_checker.current_sealed_key("comp-foo", repo_root) is None
    _write_manifest(repo_root, _valid_manifest("sha256:" + "1" * 64))

    result = _check(repo_root)
    assert field(result, "reason") == "not_sealed"
    assert field(result, "hit") is False
    assert field(result, "sealed") is False
    assert field(result, "verification_report") is None
    assert field(result, "owners") is None