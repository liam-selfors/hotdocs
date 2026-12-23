# hotdocs-criterion: sha256:23ab390157a5f25639d7ada008575372bc631602264e88e83f920ab1256009ae
import json
import copy
from pathlib import Path

import pytest

import provenance_checker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


PK = "sha256:" + "a" * 64

KIND_PYTHON_SRC = (
    "KIND = 'python'\n"
    "\n"
    "def guidance():\n"
    "    return {'generator': '', 'test_author': ''}\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {'ok': True, 'reason': '', 'versions': {'python': '3.12.4', 'packages': "
    + repr(PK)
    + "}, 'lockfile_sha256': None, 'interpreter': '/fake/python'}\n"
)

VERIFIER_SRC = (
    "GATE_VERSION = " + repr("verifier-orchestrator@2.0.0") + "\n"
    "DEFAULT_TEST_TIMEOUT = 300.0\n"
    "\n"
    "def verify(component_id, repo_root, judge=None, test_author=None):\n"
    "    raise RuntimeError('verify is not called by the checker')\n"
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


def _build_repo(repo_root, sealed=True):
    comp = repo_root / "specs" / "components" / "foo"
    comp.mkdir(parents=True, exist_ok=True)
    (comp / "component.md").write_text(_component_md(sealed), encoding="utf-8")

    vo = repo_root / "gen" / "verifier-orchestrator"
    vo.mkdir(parents=True, exist_ok=True)
    (vo / "verifier_orchestrator.py").write_text(VERIFIER_SRC, encoding="utf-8")

    kp = repo_root / "gen" / "kind-python"
    kp.mkdir(parents=True, exist_ok=True)
    (kp / "kind_python.py").write_text(KIND_PYTHON_SRC, encoding="utf-8")

    src = repo_root / "pipeline" / "foo"
    src.mkdir(parents=True, exist_ok=True)
    (src / "foo.py").write_text("def foo():\n    return 1\n", encoding="utf-8")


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


def _setup_sealed(repo_root):
    _build_repo(repo_root, sealed=True)
    key = provenance_checker.current_sealed_key("comp-foo", repo_root)
    assert key is not None
    return _valid_manifest(field(key, "source_hash"))


def _write(repo_root, document):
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
    repo_root = tmp_path / "repo"
    manifest = _setup_sealed(repo_root)
    _write(repo_root, manifest)
    result = _check(repo_root)
    assert field(result, "reason") is None
    assert field(result, "hit") is True
    assert field(result, "sealed") is True


NON_OBJECTS = ["LIST", 5, "a string", None]


@pytest.mark.parametrize("doc", NON_OBJECTS, ids=["list", "number", "string", "null"])
def test_non_object_document_is_manifest_invalid(tmp_path, doc):
    repo_root = tmp_path / "repo"
    manifest = _setup_sealed(repo_root)
    if doc == "LIST":
        doc = [manifest]
    _write(repo_root, doc)
    _assert_miss(_check(repo_root), "manifest_invalid")


TOP_LEVEL_CHANGES = [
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
    "key,value", TOP_LEVEL_CHANGES, ids=[k + "=" + repr(v) for k, v in TOP_LEVEL_CHANGES]
)
def test_top_level_field_change_is_manifest_invalid(tmp_path, key, value):
    repo_root = tmp_path / "repo"
    manifest = _setup_sealed(repo_root)
    changed = copy.deepcopy(manifest)
    changed[key] = value
    _write(repo_root, changed)
    raw = _manifest_path(repo_root).read_text(encoding="utf-8")
    if key == "version" and value == 1.0:
        assert "1.0" in raw
    _assert_miss(_check(repo_root), "manifest_invalid")


CHARACTERIZATION_CHANGES = [
    ("list", ["pass", 2, 2]),
    ("missing_total", {"overall": "pass", "criteria_passed": 2}),
    ("extra_key", {"overall": "pass", "criteria_passed": 2, "criteria_total": 2, "extra": 1}),
    ("overall_ok", {"overall": "ok", "criteria_passed": 2, "criteria_total": 2}),
    ("overall_5", {"overall": 5, "criteria_passed": 2, "criteria_total": 2}),
    ("passed_str", {"overall": "pass", "criteria_passed": "2", "criteria_total": 2}),
    ("passed_true", {"overall": "pass", "criteria_passed": True, "criteria_total": 2}),
    ("total_neg", {"overall": "pass", "criteria_passed": 2, "criteria_total": -1}),
    ("passed_gt_total", {"overall": "pass", "criteria_passed": 3, "criteria_total": 2}),
    ("pass_zero", {"overall": "pass", "criteria_passed": 0, "criteria_total": 0}),
]


@pytest.mark.parametrize(
    "value", [v for _, v in CHARACTERIZATION_CHANGES], ids=[n for n, _ in CHARACTERIZATION_CHANGES]
)
def test_characterization_change_is_manifest_invalid(tmp_path, value):
    repo_root = tmp_path / "repo"
    manifest = _setup_sealed(repo_root)
    changed = copy.deepcopy(manifest)
    changed["characterization"] = value
    _write(repo_root, changed)
    _assert_miss(_check(repo_root), "manifest_invalid")


@pytest.mark.parametrize(
    "value",
    [
        {"overall": "fail", "criteria_passed": 0, "criteria_total": 2},
        {"overall": "fail", "criteria_passed": 0, "criteria_total": 0},
    ],
    ids=["fail_0_of_2", "fail_0_of_0"],
)
def test_failed_characterization_is_valid_but_failed(tmp_path, value):
    repo_root = tmp_path / "repo"
    manifest = _setup_sealed(repo_root)
    changed = copy.deepcopy(manifest)
    changed["characterization"] = value
    _write(repo_root, changed)
    _assert_miss(_check(repo_root), "characterization_failed")


def test_not_sealed_component(tmp_path):
    repo_root = tmp_path / "repo"
    _build_repo(repo_root, sealed=False)
    assert provenance_checker.current_sealed_key("comp-foo", repo_root) is None
    _write(repo_root, _valid_manifest("sha256:" + "0" * 64))
    result = _check(repo_root)
    assert field(result, "reason") == "not_sealed"
    assert field(result, "sealed") is False
    assert field(result, "hit") is False
    assert field(result, "verification_report") is None
    assert field(result, "owners") is None
    assert field(result, "source_hash") is None
    assert field(result, "written_at") is None