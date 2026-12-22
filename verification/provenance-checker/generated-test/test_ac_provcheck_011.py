# hotdocs-criterion: sha256:3df08ce513521b048ebef4b150528aede064ce8fdb8eb3c46a045aa49c44b634
import hashlib
from pathlib import Path

import pytest

import provenance_checker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


PK = "sha256:" + "a" * 64


def _write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(data, str):
        data = data.encode("utf-8")
    path.write_bytes(data)


def _component_md(lines):
    return "---\n" + "".join(line + "\n" for line in lines) + "---\n\n# Component\n\nA fixture component.\n"


def _plant_python_adapter(repo_root):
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
            "versions": {"python": "3.12.4", "packages": PK},
            "lockfile_sha256": None,
            "interpreter": "/fake/python",
        }) + "\n"
    )
    _write(repo_root / "gen" / "kind-python" / "kind_python.py", src)


def _plant_verifier_orchestrator(repo_root):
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
    src = (
        "GATE_VERSION = " + repr("verifier-orchestrator@2.0.0") + "\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    report = dict(" + repr(report) + ")\n"
        "    report['component_id'] = component_id\n"
        "    return report\n"
    )
    _write(repo_root / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py", src)


def _build_repo(repo_root):
    _plant_python_adapter(repo_root)
    _plant_verifier_orchestrator(repo_root)
    _write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        _component_md([
            "id: comp-foo",
            "title: Foo",
            "status: draft",
            "owners: [pipeline-team, alice]",
            "sealed: true",
            "source_path: pipeline/foo/",
        ]),
    )
    _write(repo_root / "pipeline" / "foo" / "a.py", b"A=1\n")
    _write(repo_root / "pipeline" / "foo" / "sub" / "b.py", b"B=2\n")


def _expected_hash(entries):
    h = hashlib.sha256()
    for rel, content in entries:
        h.update(rel.encode("utf-8"))
        h.update(b"\0")
        h.update(content)
        h.update(b"\0")
    return "sha256:" + h.hexdigest()


def test_current_sealed_key_fields_and_hash(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build_repo(repo_root)

    key = provenance_checker.current_sealed_key("comp-foo", repo_root)
    assert key is not None
    assert list(field(key, "owners")) == ["pipeline-team", "alice"]
    assert field(key, "source_path") == "pipeline/foo/"
    assert field(key, "verifier_version") == "verifier-orchestrator@2.0.0"

    expected = _expected_hash([("a.py", b"A=1\n"), ("sub/b.py", b"B=2\n")])
    first_hash = field(key, "source_hash")
    assert first_hash == expected

    # Excluded files do not change the hash.
    _write(repo_root / "pipeline" / "foo" / "__pycache__" / "x.pyc", b"\x00\x01junk bytes")
    _write(repo_root / "pipeline" / "foo" / ".sealed-provenance.json", b'{"anything": true}\n')
    key2 = provenance_checker.current_sealed_key("comp-foo", repo_root)
    assert key2 is not None
    assert field(key2, "source_hash") == first_hash

    # A changed source file changes the hash.
    _write(repo_root / "pipeline" / "foo" / "a.py", b"A=2\n")
    key3 = provenance_checker.current_sealed_key("comp-foo", repo_root)
    assert key3 is not None
    assert field(key3, "source_hash") != first_hash


def test_current_sealed_key_returns_none_when_not_sealed(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build_repo(repo_root)

    _write(
        repo_root / "specs" / "components" / "bar" / "component.md",
        _component_md([
            "id: comp-bar",
            "title: Bar",
            "status: draft",
            "owners: [pipeline-team]",
            "sealed: false",
            "source_path: pipeline/foo/",
        ]),
    )

    assert provenance_checker.current_sealed_key("comp-bar", repo_root) is None
    assert not (repo_root / "specs" / "components" / "baz" / "component.md").exists()
    assert provenance_checker.current_sealed_key("comp-baz", repo_root) is None


@pytest.mark.parametrize(
    "slug,lines",
    [
        (
            "noowners",
            [
                "id: comp-noowners",
                "title: No Owners",
                "status: draft",
                "sealed: true",
                "source_path: pipeline/foo/",
            ],
        ),
        (
            "badowners",
            [
                "id: comp-badowners",
                "title: Bad Owners",
                "status: draft",
                "owners: [Alice]",
                "sealed: true",
                "source_path: pipeline/foo/",
            ],
        ),
        (
            "nosrc",
            [
                "id: comp-nosrc",
                "title: No Source Path",
                "status: draft",
                "owners: [pipeline-team, alice]",
                "sealed: true",
            ],
        ),
    ],
)
def test_current_sealed_key_invalid_frontmatter_raises(tmp_path, slug, lines):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build_repo(repo_root)
    _write(repo_root / "specs" / "components" / slug / "component.md", _component_md(lines))

    with pytest.raises(ValueError):
        provenance_checker.current_sealed_key("comp-" + slug, repo_root)