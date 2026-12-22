# hotdocs-criterion: sha256:bd9a8ff3176b3345c6ce1a79f9097339f2c55afe3d6ef97f12f904292763699f
import copy
import json
from pathlib import Path

import pytest

import provenance_checker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


PK = "sha256:" + "a" * 64


def _write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _plant_python_adapter(repo_root):
    provision_result = {
        "ok": True,
        "reason": "",
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
        "interpreter": "/fake/python",
    }
    src = (
        "KIND = " + repr("python") + "\n"
        "\n"
        "def guidance():\n"
        "    return " + repr({"generator": "", "test_author": ""}) + "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return " + repr(provision_result) + "\n"
    )
    _write(repo_root / "gen" / "kind-python" / "kind_python.py", src)


def _plant_verifier_orchestrator(repo_root):
    src = (
        "GATE_VERSION = " + repr("verifier-orchestrator@2.0.0") + "\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    raise RuntimeError(" + repr("verify must not be called") + ")\n"
    )
    _write(
        repo_root / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py", src
    )


def _component_md(component_id, title, sealed, source_path=None):
    lines = [
        "---",
        "id: " + component_id,
        "title: " + title,
        "status: draft",
        "owners: [pipeline-team, alice]",
        "depends_on: []",
    ]
    if sealed:
        lines.append("sealed: true")
        lines.append("source_path: " + source_path)
    lines.append("---")
    lines.append("")
    lines.append("# " + title)
    lines.append("")
    lines.append("## Purpose")
    lines.append("")
    lines.append("A fixture component.")
    lines.append("")
    return "\n".join(lines)


def _make_repo(root):
    repo_root = Path(root)
    repo_root.mkdir(parents=True, exist_ok=True)
    _plant_python_adapter(repo_root)
    _plant_verifier_orchestrator(repo_root)
    _write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        _component_md("comp-foo", "Foo", True, "pipeline/foo/"),
    )
    _write(
        repo_root / "pipeline" / "foo" / "foo.py",
        "def foo():\n    return 1\n",
    )
    _write(
        repo_root / "specs" / "components" / "bar" / "component.md",
        _component_md("comp-bar", "Bar", False),
    )
    return repo_root


def _valid_manifest(source_hash):
    return {
        "kind": "sealed-provenance",
        "version": 1,
        "component_id": "comp-foo",
        "owners": ["pipeline-team", "alice"],
        "source_path": "pipeline/foo/",
        "source_hash": source_hash,
        "verifier_version": "verifier-orchestrator@2.0.0",
        "characterization": {
            "overall": "pass",
            "criteria_passed": 2,
            "criteria_total": 2,
        },
        "written_at": "2026-11-02T00:00:00Z",
    }


def _manifest_path(repo_root):
    return repo_root / "pipeline" / "foo" / ".sealed-provenance.json"


def _setup(tmp_path):
    repo_root = _make_repo(tmp_path / "repo")
    key = provenance_checker.current_sealed_key("comp-foo", repo_root)
    assert key is not None
    source_hash = field(key, "source_hash")
    return repo_root, source_hash


def _write_manifest(repo_root, document):
    _manifest_path(repo_root).write_text(json.dumps(document), encoding="utf-8")


def _check(repo_root):
    return provenance_checker.check_sealed_provenance("comp-foo", repo_root)


def _assert_miss(result, reason):
    assert field(result, "reason") == reason
    assert field(result, "hit") is False
    assert field(result, "sealed") is True
    assert field(result, "verification_report") is None
    assert field(result, "owners") is None
    assert field(result, "source_hash") is None
    assert field(result, "written_at") is None


def test_valid_current_manifest_hits_and_is_sealed(tmp_path):
    repo_root, source_hash = _setup(tmp_path)
    _write_manifest(repo_root, _valid_manifest(source_hash))
    result = _check(repo_root)
    assert field(result, "reason") is None
    assert field(result, "hit") is True
    assert field(result, "sealed") is True


@pytest.mark.parametrize(
    "document",
    [[], [1, 2], 5, "sealed-provenance", None],
    ids=["empty-list", "list", "number", "string", "null"],
)
def test_non_object_document_is_manifest_invalid(tmp_path, document):
    repo_root, source_hash = _setup(tmp_path)
    _write_manifest(repo_root, document)
    _assert_miss(_check(repo_root), "manifest_invalid")


TOP_LEVEL_CASES = [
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
    ("source_hash", "sha256:" + "a" * 63),
    ("source_hash", "sha256:" + "A" * 64),
    ("source_hash", "sha1:" + "a" * 64),
    ("verifier_version", 5),
    ("verifier_version", "verifier-orchestrator@2"),
    ("verifier_version", "other@2.0.0"),
    ("written_at", 5),
    ("written_at", "2026-11-02"),
    ("written_at", "2026-11-02 00:00:00Z"),
    ("written_at", "2026-11-02T00:00:00"),
]


@pytest.mark.parametrize(
    "key,value",
    TOP_LEVEL_CASES,
    ids=[k + "=" + repr(v) for k, v in TOP_LEVEL_CASES],
)
def test_invalid_top_level_field_is_manifest_invalid(tmp_path, key, value):
    repo_root, source_hash = _setup(tmp_path)
    document = _valid_manifest(source_hash)
    document[key] = value
    _write_manifest(repo_root, document)
    _assert_miss(_check(repo_root), "manifest_invalid")


CHARACTERIZATION_CASES = [
    ("list", ["pass", 2, 2]),
    ("missing-criteria_total", {"overall": "pass", "criteria_passed": 2}),
    (
        "extra-key",
        {"overall": "pass", "criteria_passed": 2, "criteria_total": 2, "note": "x"},
    ),
    ("overall-ok", {"overall": "ok", "criteria_passed": 2, "criteria_total": 2}),
    ("overall-5", {"overall": 5, "criteria_passed": 2, "criteria_total": 2}),
    (
        "passed-string",
        {"overall": "pass", "criteria_passed": "2", "criteria_total": 2},
    ),
    (
        "passed-true",
        {"overall": "pass", "criteria_passed": True, "criteria_total": 2},
    ),
    ("total-negative", {"overall": "pass", "criteria_passed": 2, "criteria_total": -1}),
    (
        "passed-above-total",
        {"overall": "pass", "criteria_passed": 3, "criteria_total": 2},
    ),
    ("pass-zero", {"overall": "pass", "criteria_passed": 0, "criteria_total": 0}),
]


@pytest.mark.parametrize(
    "characterization",
    [c for _, c in CHARACTERIZATION_CASES],
    ids=[name for name, _ in CHARACTERIZATION_CASES],
)
def test_invalid_characterization_is_manifest_invalid(tmp_path, characterization):
    repo_root, source_hash = _setup(tmp_path)
    document = _valid_manifest(source_hash)
    document["characterization"] = copy.deepcopy(characterization)
    _write_manifest(repo_root, document)
    _assert_miss(_check(repo_root), "manifest_invalid")


@pytest.mark.parametrize(
    "characterization",
    [
        {"overall": "fail", "criteria_passed": 0, "criteria_total": 2},
        {"overall": "fail", "criteria_passed": 0, "criteria_total": 0},
    ],
    ids=["fail-0-of-2", "fail-0-of-0"],
)
def test_failed_characterization_is_valid_but_failed(tmp_path, characterization):
    repo_root, source_hash = _setup(tmp_path)
    document = _valid_manifest(source_hash)
    document["characterization"] = copy.deepcopy(characterization)
    _write_manifest(repo_root, document)
    _assert_miss(_check(repo_root), "characterization_failed")


def test_not_sealed_component_reports_not_sealed(tmp_path):
    repo_root, source_hash = _setup(tmp_path)
    _write_manifest(repo_root, _valid_manifest(source_hash))
    assert provenance_checker.current_sealed_key("comp-bar", repo_root) is None
    result = provenance_checker.check_sealed_provenance("comp-bar", repo_root)
    assert field(result, "reason") == "not_sealed"
    assert field(result, "sealed") is False
    assert field(result, "hit") is False
    assert field(result, "verification_report") is None
    assert field(result, "owners") is None
    assert field(result, "source_hash") is None
    assert field(result, "written_at") is None