# hotdocs-criterion: sha256:fc8dc19e511af43fea78780a6e369d6d287c21f5e28ab6505c5454674b796ef8
import hashlib
from pathlib import Path

import pytest

import provenance_checker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


VERIFIER_STANDIN = (
    "GATE_VERSION = " + repr("verifier-orchestrator@2.0.0") + "\n"
    "DEFAULT_TEST_TIMEOUT = 300.0\n"
    "\n"
    "\n"
    "def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'criteria': [],\n"
    "        'requirement_results': {},\n"
    "        'interface_drift': False,\n"
    "        'interface_drift_findings': [],\n"
    "        'mutation_score': 1.0,\n"
    "        'mutation_error': None,\n"
    "        'mutation_threshold': 0.8,\n"
    "        'mutation_mutants': 10,\n"
    "        'mutation_killed': 10,\n"
    "        'mutation_survivors': [],\n"
    "        'assets': [],\n"
    "        'drivers': [],\n"
    "        'containment': 'contained by the caller',\n"
    "        'overall': 'pass',\n"
    "    }\n"
)

DEFAULT_LINES = [
    "id: comp-foo",
    "title: Foo",
    "status: draft",
    "owners: [pipeline-team, alice]",
    "depends_on: []",
    "sealed: true",
    "source_path: pipeline/foo/",
]


def write_component(repo_root, slug, lines):
    d = repo_root / "specs" / "components" / slug
    d.mkdir(parents=True, exist_ok=True)
    text = "---\n" + "\n".join(lines) + "\n---\n\n# " + slug + "\n\n## Purpose\n\nA fixture.\n"
    (d / "component.md").write_text(text, encoding="utf-8")


def make_repo(repo_root, lines=None):
    repo_root.mkdir(parents=True, exist_ok=True)
    write_component(repo_root, "foo", DEFAULT_LINES if lines is None else lines)
    src = repo_root / "pipeline" / "foo"
    (src / "sub").mkdir(parents=True, exist_ok=True)
    (src / "a.py").write_bytes(b"A=1\n")
    (src / "sub" / "b.py").write_bytes(b"B=2\n")
    vo = repo_root / "gen" / "verifier-orchestrator"
    vo.mkdir(parents=True, exist_ok=True)
    (vo / "verifier_orchestrator.py").write_text(VERIFIER_STANDIN, encoding="utf-8")
    return repo_root


def expected_hash(entries):
    h = hashlib.sha256()
    for rel, data in entries:
        h.update(rel.encode("utf-8") + b"\x00" + data + b"\x00")
    return "sha256:" + h.hexdigest()


def test_sealed_key_fields_and_hash(tmp_path):
    repo_root = make_repo(tmp_path / "repo")
    key = provenance_checker.current_sealed_key("comp-foo", repo_root)
    assert key is not None
    assert list(field(key, "owners")) == ["pipeline-team", "alice"]
    assert field(key, "source_path") == "pipeline/foo/"
    assert field(key, "verifier_version") == "verifier-orchestrator@2.0.0"
    want = expected_hash([("a.py", b"A=1\n"), ("sub/b.py", b"B=2\n")])
    assert field(key, "source_hash") == want

    src = repo_root / "pipeline" / "foo"
    (src / "__pycache__").mkdir()
    (src / "__pycache__" / "x.pyc").write_bytes(b"\x00junk")
    (src / ".sealed-provenance.json").write_text('{"anything": 1}\n', encoding="utf-8")
    key2 = provenance_checker.current_sealed_key("comp-foo", repo_root)
    assert field(key2, "source_hash") == want

    (src / "a.py").write_bytes(b"A=2\n")
    key3 = provenance_checker.current_sealed_key("comp-foo", repo_root)
    assert field(key3, "source_hash") != want


def test_not_sealed_returns_none(tmp_path):
    lines = [l if l != "sealed: true" else "sealed: false" for l in DEFAULT_LINES]
    repo_root = make_repo(tmp_path / "repo", lines)
    assert provenance_checker.current_sealed_key("comp-foo", repo_root) is None
    assert provenance_checker.current_sealed_key("comp-bar", repo_root) is None


@pytest.mark.parametrize(
    "lines",
    [
        [l for l in DEFAULT_LINES if not l.startswith("owners:")],
        [("owners: [Alice]" if l.startswith("owners:") else l) for l in DEFAULT_LINES],
        [l for l in DEFAULT_LINES if not l.startswith("source_path:")],
    ],
    ids=["no-owners", "owners-uppercase", "no-source-path"],
)
def test_invalid_sealed_frontmatter_raises(tmp_path, lines):
    repo_root = make_repo(tmp_path / "repo", lines)
    with pytest.raises(ValueError):
        provenance_checker.current_sealed_key("comp-foo", repo_root)