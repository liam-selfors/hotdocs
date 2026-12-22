# hotdocs-criterion: sha256:24dbfeb97b95e8589863fe0e4e3a32757d87d58d4532d7668f74a356cfcff7f5
import json
from pathlib import Path

import pytest

import provenance_checker


VALID_MANIFEST = {
    "kind": "sealed-provenance",
    "version": 1,
    "component_id": "comp-foo",
    "owners": ["pipeline-team", "alice"],
    "source_path": "pipeline/foo/",
    "source_hash": None,  # filled from current_sealed_key
    "verifier_version": "verifier-orchestrator@2.0.0",
    "characterization": {"overall": "pass", "criteria_passed": 2, "criteria_total": 2},
    "written_at": "2026-11-02T00:00:00Z",
}

NULL_ON_MISS = ("verification_report", "owners", "source_hash", "written_at")


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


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
        "    raise RuntimeError(" + repr("verify must not be called") + ")\n"
    )
    _write(repo_root / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py", src)


def _build_repo(repo_root, sealed=True):
    _plant_python_adapter(repo_root)
    _plant_verifier(repo_root)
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
    lines += ["---", "", "# Foo", "", "## Purpose", "", "A fixture component.", ""]
    _write(repo_root / "specs" / "components" / "foo" / "component.md", "\n".join(lines))
    _write(repo_root / "pipeline" / "foo" / "foo.py", "def answer():\n    return 42\n")


def _manifest_path(repo_root):
    return repo_root / "pipeline" / "foo" / ".sealed-provenance.json"


def _valid_manifest(repo_root):
    key = provenance_checker.current_sealed_key("comp-foo", repo_root)
    assert key is not None
    m = json.loads(json.dumps(VALID_MANIFEST))
    m["source_hash"] = field(key, "source_hash")
    return m


def _write_manifest(repo_root, document):
    _write(_manifest_path(repo_root), json.dumps(document))


def _check(repo_root):
    return provenance_checker.check_sealed_provenance("comp-foo", repo_root)


def _assert_miss(result, reason):
    assert field(result, "reason") == reason
    assert field(result, "sealed") is True
    assert field(result, "hit") is False
    for name in NULL_ON_MISS:
        assert field(result, name) is None, name


def test_valid_current_manifest_is_a_hit(tmp_path):
    _build_repo(tmp_path)
    _write_manifest(tmp_path, _valid_manifest(tmp_path))
    result = _check(tmp_path)
    assert field(result, "reason") is None
    assert field(result, "hit") is True
    assert field(result, "sealed") is True


@pytest.mark.parametrize("document", [["a", 1], 5, "sealed-provenance", None])
def test_non_object_document_is_invalid(tmp_path, document):
    _build_repo(tmp_path)
    _valid_manifest(tmp_path)
    _write_manifest(tmp_path, document)
    _assert_miss(_check(tmp_path), "manifest_invalid")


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


@pytest.mark.parametrize("name,value", TOP_LEVEL_CHANGES)
def test_invalid_top_level_field(tmp_path, name, value):
    _build_repo(tmp_path)
    m = _valid_manifest(tmp_path)
    m[name] = value
    _write_manifest(tmp_path, m)
    raw = json.loads(_manifest_path(tmp_path).read_text(encoding="utf-8"))
    if name == "version" and value == 1.0:
        assert isinstance(raw["version"], float)
    _assert_miss(_check(tmp_path), "manifest_invalid")


def _char(**changes):
    c = {"overall": "pass", "criteria_passed": 2, "criteria_total": 2}
    c.update(changes)
    return c


def _char_missing_total():
    c = _char()
    del c["criteria_total"]
    return c


def _char_extra():
    c = _char()
    c["extra"] = 1
    return c


CHARACTERIZATION_CHANGES = [
    ["pass", 2, 2],
    _char_missing_total(),
    _char_extra(),
    _char(overall="ok"),
    _char(overall=5),
    _char(criteria_passed="2"),
    _char(criteria_passed=True),
    _char(criteria_total=-1),
    _char(criteria_passed=3, criteria_total=2),
    _char(overall="pass", criteria_passed=0, criteria_total=0),
]


@pytest.mark.parametrize("characterization", CHARACTERIZATION_CHANGES)
def test_invalid_characterization(tmp_path, characterization):
    _build_repo(tmp_path)
    m = _valid_manifest(tmp_path)
    m["characterization"] = characterization
    _write_manifest(tmp_path, m)
    _assert_miss(_check(tmp_path), "manifest_invalid")


@pytest.mark.parametrize(
    "characterization",
    [
        {"overall": "fail", "criteria_passed": 0, "criteria_total": 2},
        {"overall": "fail", "criteria_passed": 0, "criteria_total": 0},
    ],
)
def test_failed_characterization_is_valid(tmp_path, characterization):
    _build_repo(tmp_path)
    m = _valid_manifest(tmp_path)
    m["characterization"] = characterization
    _write_manifest(tmp_path, m)
    _assert_miss(_check(tmp_path), "characterization_failed")


def test_not_sealed_component(tmp_path):
    _build_repo(tmp_path, sealed=False)
    assert provenance_checker.current_sealed_key("comp-foo", tmp_path) is None
    result = _check(tmp_path)
    assert field(result, "reason") == "not_sealed"
    assert field(result, "sealed") is False
    assert field(result, "hit") is False
    for name in NULL_ON_MISS:
        assert field(result, name) is None, name