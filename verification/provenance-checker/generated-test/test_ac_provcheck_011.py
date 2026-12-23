# hotdocs-criterion: sha256:c61afd2c527ab133d804f43e0779b474ed2817d61ef16ebc6a4c0a21fc66f1b9
import hashlib
from pathlib import Path

import pytest

import provenance_checker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write_component(repo_root, slug, extra_lines, owners_line="owners: [pipeline-team, alice]"):
    lines = ["---", "id: comp-" + slug, "title: Foo " + slug, "status: draft"]
    if owners_line is not None:
        lines.append(owners_line)
    lines.extend(extra_lines)
    lines.append("---")
    lines.append("")
    lines.append("# " + slug)
    lines.append("")
    lines.append("A fixture component.")
    lines.append("")
    path = repo_root / "specs" / "components" / slug / "component.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")


def write_fake_verifier(repo_root):
    src = (
        "GATE_VERSION = " + repr("verifier-orchestrator@2.0.0") + "\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "\n"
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
    path = repo_root / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(src, encoding="utf-8")


def build_repo(repo_root):
    write_component(repo_root, "foo", ["sealed: true", "source_path: pipeline/foo/"])
    src = repo_root / "pipeline" / "foo"
    (src / "sub").mkdir(parents=True, exist_ok=True)
    (src / "a.py").write_bytes(b"A=1\n")
    (src / "sub" / "b.py").write_bytes(b"B=2\n")
    write_fake_verifier(repo_root)


def expected_hash(entries):
    h = hashlib.sha256()
    for rel, data in entries:
        h.update(rel.encode("utf-8"))
        h.update(b"\x00")
        h.update(data)
        h.update(b"\x00")
    return "sha256:" + h.hexdigest()


def test_sealed_key_fields_and_hash(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_repo(repo_root)

    key = provenance_checker.current_sealed_key("comp-foo", repo_root)
    assert key is not None
    assert list(field(key, "owners")) == ["pipeline-team", "alice"]
    assert field(key, "source_path") == "pipeline/foo/"
    assert field(key, "verifier_version") == "verifier-orchestrator@2.0.0"
    expected = expected_hash([("a.py", b"A=1\n"), ("sub/b.py", b"B=2\n")])
    first_hash = field(key, "source_hash")
    assert first_hash == expected

    # Excluded files do not change the hash.
    src = repo_root / "pipeline" / "foo"
    (src / "__pycache__").mkdir()
    (src / "__pycache__" / "x.pyc").write_bytes(b"\x00\x01garbage")
    (src / ".sealed-provenance.json").write_text('{"anything": 1}', encoding="utf-8")
    key2 = provenance_checker.current_sealed_key("comp-foo", repo_root)
    assert field(key2, "source_hash") == first_hash

    # A changed file changes the hash.
    (src / "a.py").write_bytes(b"A=2\n")
    key3 = provenance_checker.current_sealed_key("comp-foo", repo_root)
    assert field(key3, "source_hash") != first_hash
    assert field(key3, "source_hash") == expected_hash(
        [("a.py", b"A=2\n"), ("sub/b.py", b"B=2\n")]
    )


def test_not_sealed_or_missing_returns_none(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_repo(repo_root)
    write_component(repo_root, "bar", ["sealed: false", "source_path: pipeline/bar/"])

    assert provenance_checker.current_sealed_key("comp-bar", repo_root) is None
    assert provenance_checker.current_sealed_key("comp-baz", repo_root) is None


@pytest.mark.parametrize(
    "slug,owners_line,extra",
    [
        ("no-owners", None, ["sealed: true", "source_path: pipeline/foo/"]),
        ("bad-owners", "owners: [Alice]", ["sealed: true", "source_path: pipeline/foo/"]),
        ("no-source", "owners: [pipeline-team, alice]", ["sealed: true"]),
    ],
)
def test_invalid_sealed_frontmatter_raises(tmp_path, slug, owners_line, extra):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_repo(repo_root)
    write_component(repo_root, slug, extra, owners_line=owners_line)

    with pytest.raises(ValueError):
        provenance_checker.current_sealed_key("comp-" + slug, repo_root)