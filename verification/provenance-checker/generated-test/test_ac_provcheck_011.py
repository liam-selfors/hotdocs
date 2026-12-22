# hotdocs-criterion: sha256:91fe99c1d76fb84bcb50d0ac7a9c05812eeef9a6a35aad9b45f893cebf7a62b4
import hashlib
from pathlib import Path

import pytest

import provenance_checker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


PYTHON_ADAPTER_SRC = (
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


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def write_component(repo_root, slug, frontmatter_lines):
    lines = ["---"] + list(frontmatter_lines) + ["---", "", "# " + slug, "", "Body.", ""]
    write(
        repo_root / "specs" / "components" / slug / "component.md",
        "\n".join(lines),
    )


def base_lines(slug, extra):
    return [
        "id: comp-" + slug,
        "title: " + slug.capitalize() + " Component",
        "status: draft",
    ] + list(extra)


def build_repo(repo_root):
    write(repo_root / "gen" / "kind-python" / "kind_python.py", PYTHON_ADAPTER_SRC)
    write(
        repo_root / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py",
        "GATE_VERSION = " + repr("verifier-orchestrator@2.0.0") + "\n",
    )
    write_component(
        repo_root,
        "foo",
        base_lines(
            "foo",
            [
                "owners: [pipeline-team, alice]",
                "sealed: true",
                "source_path: pipeline/foo/",
            ],
        ),
    )
    (repo_root / "pipeline" / "foo" / "sub").mkdir(parents=True, exist_ok=True)
    (repo_root / "pipeline" / "foo" / "a.py").write_bytes(b"A=1\n")
    (repo_root / "pipeline" / "foo" / "sub" / "b.py").write_bytes(b"B=2\n")


def expected_hash(entries):
    h = hashlib.sha256()
    for rel, data in entries:
        h.update(rel.encode("utf-8"))
        h.update(b"\x00")
        h.update(data)
        h.update(b"\x00")
    return "sha256:" + h.hexdigest()


def test_current_sealed_key_fields_and_hash(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_repo(repo_root)

    key = provenance_checker.current_sealed_key("comp-foo", repo_root)
    assert key is not None
    assert list(field(key, "owners")) == ["pipeline-team", "alice"]
    assert field(key, "source_path") == "pipeline/foo/"
    assert field(key, "verifier_version") == "verifier-orchestrator@2.0.0"

    want = expected_hash([("a.py", b"A=1\n"), ("sub/b.py", b"B=2\n")])
    first = field(key, "source_hash")
    assert first == want

    # Excluded files do not change the hash.
    (repo_root / "pipeline" / "foo" / "__pycache__").mkdir()
    (repo_root / "pipeline" / "foo" / "__pycache__" / "x.pyc").write_bytes(b"\x00junk bytes")
    (repo_root / "pipeline" / "foo" / ".sealed-provenance.json").write_text(
        '{"anything": true}', encoding="utf-8"
    )
    key2 = provenance_checker.current_sealed_key("comp-foo", repo_root)
    assert field(key2, "source_hash") == first

    # Changing a source file changes the hash.
    (repo_root / "pipeline" / "foo" / "a.py").write_bytes(b"A=2\n")
    key3 = provenance_checker.current_sealed_key("comp-foo", repo_root)
    assert field(key3, "source_hash") != first
    assert field(key3, "source_hash") == expected_hash(
        [("a.py", b"A=2\n"), ("sub/b.py", b"B=2\n")]
    )


def test_not_sealed_or_missing_returns_none(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_repo(repo_root)
    write_component(
        repo_root,
        "bar",
        base_lines(
            "bar",
            ["owners: [pipeline-team]", "sealed: false", "source_path: pipeline/bar/"],
        ),
    )
    assert provenance_checker.current_sealed_key("comp-bar", repo_root) is None
    assert not (repo_root / "specs" / "components" / "baz" / "component.md").exists()
    assert provenance_checker.current_sealed_key("comp-baz", repo_root) is None


@pytest.mark.parametrize(
    "extra",
    [
        ["sealed: true", "source_path: pipeline/foo/"],
        ["owners: [Alice]", "sealed: true", "source_path: pipeline/foo/"],
        ["owners: [pipeline-team, alice]", "sealed: true"],
    ],
    ids=["no-owners", "bad-owner", "no-source-path"],
)
def test_sealed_with_bad_frontmatter_raises(tmp_path, extra):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_repo(repo_root)
    write_component(repo_root, "foo", base_lines("foo", extra))
    with pytest.raises(ValueError):
        provenance_checker.current_sealed_key("comp-foo", repo_root)