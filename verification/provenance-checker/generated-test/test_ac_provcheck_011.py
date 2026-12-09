# hotdocs-criterion: sha256:070fac6cf69ec1346b5b7b45096943676179c7a44aa14b4f8d0a5f22bdaee444
import hashlib
from pathlib import Path

import pytest

import provenance_checker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


PK = "sha256:" + "a" * 64


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))


def _plant_python_adapter(repo_root):
    provision_result = {
        "ok": True,
        "reason": "",
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
        "interpreter": "/fake/python",
    }
    guidance_result = {"generator": "", "test_author": ""}
    src = (
        "KIND = " + repr("python") + "\n"
        "\n"
        "def guidance():\n"
        "    return " + repr(guidance_result) + "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return " + repr(provision_result) + "\n"
    )
    _write(repo_root / "gen" / "kind-python" / "kind_python.py", src)


def _plant_verifier_orchestrator(repo_root):
    report = {
        "component_id": "comp-x",
        "criteria": [],
        "requirement_results": {},
        "interface_drift": False,
        "mutation_score": None,
        "mutation_error": None,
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
    _write(
        repo_root / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py",
        src,
    )


def _component_md(slug, extra_lines):
    lines = [
        "---",
        "id: comp-" + slug,
        "title: Component " + slug,
        "status: draft",
    ]
    lines.extend(extra_lines)
    lines.append("---")
    lines.append("")
    lines.append("# Component " + slug)
    lines.append("")
    lines.append("## Purpose")
    lines.append("")
    lines.append("A fixture component.")
    lines.append("")
    return "\n".join(lines)


def _plant_component(repo_root, slug, extra_lines):
    _write(
        repo_root / "specs" / "components" / slug / "component.md",
        _component_md(slug, extra_lines),
    )


@pytest.fixture
def repo_root(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    _plant_python_adapter(root)
    _plant_verifier_orchestrator(root)
    _plant_component(
        root,
        "foo",
        [
            "owners: [pipeline-team, alice]",
            "sealed: true",
            "source_path: pipeline/foo/",
        ],
    )
    _write(root / "pipeline" / "foo" / "a.py", "A=1\n")
    _write(root / "pipeline" / "foo" / "sub" / "b.py", "B=2\n")
    return root


def _expected_hash(a_content):
    data = (
        b"a.py" + b"\x00" + a_content + b"\x00"
        + b"sub/b.py" + b"\x00" + b"B=2\n" + b"\x00"
    )
    return "sha256:" + hashlib.sha256(data).hexdigest()


def test_sealed_key_fields_and_hash(repo_root):
    key = provenance_checker.current_sealed_key("comp-foo", repo_root)
    assert key is not None
    assert list(field(key, "owners")) == ["pipeline-team", "alice"]
    assert field(key, "source_path") == "pipeline/foo/"
    assert field(key, "verifier_version") == "verifier-orchestrator@2.0.0"
    assert field(key, "source_hash") == _expected_hash(b"A=1\n")


def test_pycache_and_sealed_manifest_are_excluded(repo_root):
    before = field(
        provenance_checker.current_sealed_key("comp-foo", repo_root), "source_hash"
    )
    pycache = repo_root / "pipeline" / "foo" / "__pycache__" / "x.pyc"
    pycache.parent.mkdir(parents=True, exist_ok=True)
    pycache.write_bytes(b"\x00\x01garbage bytes")
    (repo_root / "pipeline" / "foo" / ".sealed-provenance.json").write_bytes(
        b'{"anything": true}\n'
    )
    after = field(
        provenance_checker.current_sealed_key("comp-foo", repo_root), "source_hash"
    )
    assert after == before
    assert after == _expected_hash(b"A=1\n")


def test_changed_source_changes_hash(repo_root):
    before = field(
        provenance_checker.current_sealed_key("comp-foo", repo_root), "source_hash"
    )
    (repo_root / "pipeline" / "foo" / "a.py").write_bytes(b"A=2\n")
    after = field(
        provenance_checker.current_sealed_key("comp-foo", repo_root), "source_hash"
    )
    assert after != before
    assert after == _expected_hash(b"A=2\n")


def test_not_sealed_and_missing_component_return_none(repo_root):
    _plant_component(
        repo_root,
        "unsealed",
        [
            "owners: [pipeline-team]",
            "sealed: false",
            "source_path: pipeline/unsealed/",
        ],
    )
    _write(repo_root / "pipeline" / "unsealed" / "u.py", "U=1\n")
    assert provenance_checker.current_sealed_key("comp-unsealed", repo_root) is None
    assert not (
        repo_root / "specs" / "components" / "absent" / "component.md"
    ).exists()
    assert provenance_checker.current_sealed_key("comp-absent", repo_root) is None


@pytest.mark.parametrize(
    "slug, extra_lines",
    [
        ("noowners", ["sealed: true", "source_path: pipeline/noowners/"]),
        (
            "badowner",
            [
                "owners: [Alice]",
                "sealed: true",
                "source_path: pipeline/badowner/",
            ],
        ),
        ("nosource", ["owners: [pipeline-team]", "sealed: true"]),
    ],
)
def test_invalid_sealed_frontmatter_raises_value_error(repo_root, slug, extra_lines):
    _plant_component(repo_root, slug, extra_lines)
    _write(repo_root / "pipeline" / slug / "x.py", "X=1\n")
    with pytest.raises(ValueError):
        provenance_checker.current_sealed_key("comp-" + slug, repo_root)