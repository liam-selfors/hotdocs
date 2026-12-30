# hotdocs-criterion: sha256:dfa539fd7427dcfc7fce0ec6481c1aed3e68cf2180ef5bd1f73b8252da6606f4
import json
from pathlib import Path

import pytest

import provenance_checker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


PK = "sha256:" + "a" * 64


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


def _python_adapter_source():
    provision_result = {
        "ok": True,
        "reason": "",
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
        "interpreter": "/fake/python",
    }
    guidance_result = {"generator": "", "test_author": ""}
    return (
        "KIND = " + repr("python") + "\n"
        "\n"
        "def guidance():\n"
        "    return " + repr(guidance_result) + "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return " + repr(provision_result) + "\n"
    )


def _verifier_source():
    v_report = {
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
    return (
        "GATE_VERSION = " + repr("verifier-orchestrator@2.0.0") + "\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):\n"
        "    report = dict(" + repr(v_report) + ")\n"
        "    report['component_id'] = component_id\n"
        "    return report\n"
    )


def _build_fixture(repo_root, sealed=True):
    _write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        _component_md(sealed),
    )
    _write(repo_root / "pipeline" / "foo" / "a.py", "A=1\n")
    _write(repo_root / "pipeline" / "foo" / "sub" / "b.py", "B=2\n")
    _write(
        repo_root / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py",
        _verifier_source(),
    )
    _write(repo_root / "gen" / "kind-python" / "kind_python.py", _python_adapter_source())


def _source_hash(repo_root):
    key = provenance_checker.current_sealed_key("comp-foo", repo_root)
    assert key is not None
    return field(key, "source_hash")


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


def _write_manifest_doc(repo_root, doc):
    _write(_manifest_path(repo_root), json.dumps(doc))


def _check(repo_root):
    return provenance_checker.check_sealed_provenance("comp-foo", repo_root)


def test_valid_current_manifest_hits_and_is_sealed(tmp_path):
    repo_root = tmp_path / "repo"
    _build_fixture(repo_root)
    _write_manifest_doc(repo_root, _valid_manifest(_source_hash(repo_root)))
    result = _check(repo_root)
    assert field(result, "reason") is None
    assert field(result, "hit") is True
    assert field(result, "sealed") is True


@pytest.mark.parametrize("doc", [[], 5, "sealed-provenance", None], ids=["list", "number", "string", "null"])
def test_non_object_manifest_is_invalid(tmp_path, doc):
    repo_root = tmp_path / "repo"
    _build_fixture(repo_root)
    _source_hash(repo_root)
    _write_manifest_doc(repo_root, doc)
    result = _check(repo_root)
    assert field(result, "reason") == "manifest_invalid"
    assert field(result, "sealed") is True
    assert field(result, "hit") is False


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
    "key,value",
    TOP_LEVEL_CHANGES,
    ids=[str(i) + "-" + k for i, (k, _) in enumerate(TOP_LEVEL_CHANGES)],
)
def test_invalid_top_level_field_is_manifest_invalid(tmp_path, key, value):
    repo_root = tmp_path / "repo"
    _build_fixture(repo_root)
    doc = _valid_manifest(_source_hash(repo_root))
    doc[key] = value
    _write_manifest_doc(repo_root, doc)
    result = _check(repo_root)
    assert field(result, "reason") == "manifest_invalid"
    assert field(result, "sealed") is True
    assert field(result, "hit") is False


CHARACTERIZATION_CHANGES = [
    ("list", []),
    ("missing-total", {"overall": "pass", "criteria_passed": 2}),
    ("extra-key", {"overall": "pass", "criteria_passed": 2, "criteria_total": 2, "extra": 1}),
    ("overall-ok", {"overall": "ok", "criteria_passed": 2, "criteria_total": 2}),
    ("overall-5", {"overall": 5, "criteria_passed": 2, "criteria_total": 2}),
    ("passed-string", {"overall": "pass", "criteria_passed": "2", "criteria_total": 2}),
    ("passed-true", {"overall": "pass", "criteria_passed": True, "criteria_total": 2}),
    ("total-negative", {"overall": "pass", "criteria_passed": 2, "criteria_total": -1}),
    ("passed-over-total", {"overall": "pass", "criteria_passed": 3, "criteria_total": 2}),
    ("pass-zero-zero", {"overall": "pass", "criteria_passed": 0, "criteria_total": 0}),
]


@pytest.mark.parametrize(
    "characterization",
    [c for _, c in CHARACTERIZATION_CHANGES],
    ids=[n for n, _ in CHARACTERIZATION_CHANGES],
)
def test_invalid_characterization_is_manifest_invalid(tmp_path, characterization):
    repo_root = tmp_path / "repo"
    _build_fixture(repo_root)
    doc = _valid_manifest(_source_hash(repo_root))
    doc["characterization"] = characterization
    _write_manifest_doc(repo_root, doc)
    result = _check(repo_root)
    assert field(result, "reason") == "manifest_invalid"
    assert field(result, "sealed") is True
    assert field(result, "hit") is False


@pytest.mark.parametrize(
    "characterization",
    [
        {"overall": "fail", "criteria_passed": 0, "criteria_total": 2},
        {"overall": "fail", "criteria_passed": 0, "criteria_total": 0},
    ],
    ids=["fail-0-of-2", "fail-0-of-0"],
)
def test_failed_characterization_is_valid_and_characterization_failed(tmp_path, characterization):
    repo_root = tmp_path / "repo"
    _build_fixture(repo_root)
    doc = _valid_manifest(_source_hash(repo_root))
    doc["characterization"] = characterization
    _write_manifest_doc(repo_root, doc)
    result = _check(repo_root)
    assert field(result, "reason") == "characterization_failed"
    assert field(result, "sealed") is True
    assert field(result, "hit") is False


def test_not_sealed_component_reports_not_sealed_and_sealed_false(tmp_path):
    repo_root = tmp_path / "repo"
    _build_fixture(repo_root)
    doc = _valid_manifest(_source_hash(repo_root))
    _write_manifest_doc(repo_root, doc)
    _write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        _component_md(False),
    )
    assert provenance_checker.current_sealed_key("comp-foo", repo_root) is None
    result = _check(repo_root)
    assert field(result, "reason") == "not_sealed"
    assert field(result, "sealed") is False
    assert field(result, "hit") is False