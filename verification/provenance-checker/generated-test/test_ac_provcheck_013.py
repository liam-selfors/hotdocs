# hotdocs-criterion: sha256:0c25c68e14ed8400605e0a9966ad4510501928713a884e111424992d3a883ba0
import hashlib
import json
from pathlib import Path

import pytest

import provenance_checker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


NULL_ON_MISS = ("verification_report", "owners", "source_hash", "written_at")


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _plant_python_adapter(repo_root):
    pk = "sha256:" + "a" * 64
    src = (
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
    _write(repo_root / "gen" / "kind-python" / "kind_python.py", src)


def _plant_verifier(repo_root):
    src = (
        "GATE_VERSION = " + repr("verifier-orchestrator@2.0.0") + "\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    return " + "dict(component_id=component_id, criteria=[], "
        "requirement_results=dict(), interface_drift=False, "
        "mutation_score=None, mutation_error=None, assets=[], drivers=[], "
        "overall=" + repr("pass") + ")\n"
    )
    _write(repo_root / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py", src)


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
    lines += [
        "---",
        "",
        "# Foo",
        "",
        "## Purpose",
        "",
        "A fixture component.",
        "",
    ]
    return "\n".join(lines)


def _build_repo(repo_root, sealed=True):
    _plant_python_adapter(repo_root)
    _plant_verifier(repo_root)
    _write(repo_root / "specs" / "components" / "foo" / "component.md", _component_md(sealed))
    _write(repo_root / "pipeline" / "foo" / "foo.py", "def answer():\n    return 42\n")


def _valid_manifest(source_hash):
    return {
        "kind": "sealed-provenance",
        "version": 1,
        "component_id": "comp-foo",
        "owners": ["pipeline-team", "alice"],
        "source_path": "pipeline/foo/",
        "source_hash": source_hash,
        "verifier_version": "verifier-orchestrator@2.0.0",
        "characterization": {"overall": "pass", "criteria_passed": 2, "criteria_total": 2},
        "written_at": "2026-11-02T00:00:00Z",
    }


def _manifest_path(repo_root):
    return repo_root / "pipeline" / "foo" / ".sealed-provenance.json"


def _write_manifest(repo_root, document):
    _write(_manifest_path(repo_root), json.dumps(document))


@pytest.fixture
def sealed_repo(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build_repo(repo_root, sealed=True)
    key = provenance_checker.current_sealed_key("comp-foo", repo_root)
    assert key is not None
    source_hash = field(key, "source_hash")
    return repo_root, source_hash


def _check(repo_root):
    return provenance_checker.check_sealed_provenance("comp-foo", repo_root)


def _assert_miss(result, reason):
    assert field(result, "reason") == reason
    assert field(result, "hit") is False
    assert field(result, "sealed") is True
    for name in NULL_ON_MISS:
        assert field(result, name) is None, name
    assert field(result, "license_scan") is None
    assert field(result, "secret_scan") is None


def test_valid_current_manifest_is_a_hit(sealed_repo):
    repo_root, source_hash = sealed_repo
    _write_manifest(repo_root, _valid_manifest(source_hash))
    result = _check(repo_root)
    assert field(result, "reason") is None
    assert field(result, "hit") is True
    assert field(result, "sealed") is True


@pytest.mark.parametrize(
    "document",
    [[1, 2], 5, "sealed-provenance", None],
    ids=["list", "number", "string", "null"],
)
def test_non_object_manifest_is_invalid(sealed_repo, document):
    repo_root, _ = sealed_repo
    _write_manifest(repo_root, document)
    _assert_miss(_check(repo_root), "manifest_invalid")


FIELD_CHANGES = [
    ("kind", "sealed"),
    ("kind", 5),
    ("version", 2),
    ("version", "1"),
    ("version", 1.0),
    ("component_id", 5),
    ("component_id", "Comp-foo"),
    ("component_id", "foo"),
    ("owners", "pipeline-team"),
    ("owners", []),
    ("owners", [5]),
    ("owners", ["pipeline-team", ""]),
    ("owners", ["Pipeline"]),
    ("source_path", 5),
    ("source_path", "../x/"),
    ("source_path", "gen/foo/"),
    ("source_path", "/abs/"),
    ("source_path", "a b/"),
    ("source_hash", 5),
    ("source_hash", "sha256:" + "0" * 63),
    ("source_hash", "sha256:" + "A" * 64),
    ("source_hash", "sha1:" + "0" * 64),
    ("verifier_version", 5),
    ("verifier_version", "verifier-orchestrator@2"),
    ("verifier_version", "other@2.0.0"),
    ("written_at", 5),
    ("written_at", "2026-11-02"),
    ("written_at", "2026-11-02 00:00:00Z"),
    ("written_at", "2026-11-02T00:00:00"),
]


@pytest.mark.parametrize(
    "name,value",
    FIELD_CHANGES,
    ids=[n + "=" + repr(v) for n, v in FIELD_CHANGES],
)
def test_invalid_top_level_field_is_invalid(sealed_repo, name, value):
    repo_root, source_hash = sealed_repo
    document = _valid_manifest(source_hash)
    document[name] = value
    _write_manifest(repo_root, document)
    raw = _manifest_path(repo_root).read_text(encoding="utf-8")
    if name == "version" and isinstance(value, float):
        assert '"version": 1.0' in raw
    _assert_miss(_check(repo_root), "manifest_invalid")


CHARACTERIZATION_CHANGES = [
    ("list", ["pass", 2, 2]),
    ("missing_total", {"overall": "pass", "criteria_passed": 2}),
    ("extra_key", {"overall": "pass", "criteria_passed": 2, "criteria_total": 2, "extra": 1}),
    ("overall_ok", {"overall": "ok", "criteria_passed": 2, "criteria_total": 2}),
    ("overall_5", {"overall": 5, "criteria_passed": 2, "criteria_total": 2}),
    ("passed_string", {"overall": "pass", "criteria_passed": "2", "criteria_total": 2}),
    ("passed_true", {"overall": "pass", "criteria_passed": True, "criteria_total": 2}),
    ("total_negative", {"overall": "pass", "criteria_passed": 2, "criteria_total": -1}),
    ("passed_above_total", {"overall": "pass", "criteria_passed": 3, "criteria_total": 2}),
    ("pass_zero_zero", {"overall": "pass", "criteria_passed": 0, "criteria_total": 0}),
]


@pytest.mark.parametrize(
    "characterization",
    [c for _, c in CHARACTERIZATION_CHANGES],
    ids=[i for i, _ in CHARACTERIZATION_CHANGES],
)
def test_invalid_characterization_is_invalid(sealed_repo, characterization):
    repo_root, source_hash = sealed_repo
    document = _valid_manifest(source_hash)
    document["characterization"] = characterization
    _write_manifest(repo_root, document)
    _assert_miss(_check(repo_root), "manifest_invalid")


@pytest.mark.parametrize(
    "characterization",
    [
        {"overall": "fail", "criteria_passed": 0, "criteria_total": 2},
        {"overall": "fail", "criteria_passed": 0, "criteria_total": 0},
    ],
    ids=["fail_0_of_2", "fail_0_of_0"],
)
def test_failed_characterization_is_valid_but_failed(sealed_repo, characterization):
    repo_root, source_hash = sealed_repo
    document = _valid_manifest(source_hash)
    document["characterization"] = characterization
    _write_manifest(repo_root, document)
    _assert_miss(_check(repo_root), "characterization_failed")


def test_not_sealed_component(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build_repo(repo_root, sealed=False)
    assert provenance_checker.current_sealed_key("comp-foo", repo_root) is None
    digest = hashlib.sha256(b"x").hexdigest()
    _write_manifest(repo_root, _valid_manifest("sha256:" + digest))
    result = _check(repo_root)
    assert field(result, "reason") == "not_sealed"
    assert field(result, "sealed") is False
    assert field(result, "hit") is False
    for name in NULL_ON_MISS:
        assert field(result, name) is None, name