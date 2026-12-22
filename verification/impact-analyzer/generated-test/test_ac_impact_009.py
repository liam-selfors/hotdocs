# hotdocs-criterion: sha256:8160106ed26e26fa64b873b83ade7312e92f42ed1e7c9958155bdc04bee09613
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import impact_analyzer


SECTIONS = [
    "Purpose",
    "Scope",
    "Definitions",
    "Behavior",
    "Interfaces",
    "Acceptance criteria",
    "Open questions",
    "Change log",
]

GRAPH_ARTIFACT_NAMES = {
    "corpus-graph.json",
    "corpus_graph.json",
    "corpus-graph.duckdb",
    "corpus_graph.duckdb",
    "graph.json",
}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def git(repo, *args):
    subprocess.run(
        [
            "git",
            "-c",
            "user.name=hotdocs-test",
            "-c",
            "user.email=test@example.com",
            "-c",
            "commit.gpgsign=false",
        ]
        + list(args),
        cwd=str(repo),
        check=True,
        capture_output=True,
    )


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def library_text(signature):
    return "# Library\n\n```\n" + signature + "\n```\n"


def write_component(repo, slug, depends_on=None):
    upper = slug.upper()
    title = slug.title()
    root = repo / "specs" / "components" / slug

    lines = [
        "---",
        "id: comp-" + slug,
        "title: " + title,
        "status: draft",
        "owners: [test-team]",
        "sealed: true",
        "source_path: legacy/" + slug + "/",
    ]
    if depends_on:
        lines.append("depends_on: [" + ", ".join(depends_on) + "]")
    lines.append("---")
    lines.append("")
    lines.append("# " + title)
    for section in SECTIONS:
        lines.append("")
        lines.append("## " + section)
        lines.append("")
        lines.append("Text for " + section.lower() + ".")
    write(root / "component.md", "\n".join(lines) + "\n")

    req_id = "R-" + upper + "-001"
    ac_id = "AC-" + upper + "-001"
    write(
        root / "requirements" / (req_id + ".md"),
        "# " + req_id + "\n\nThe component MUST return its input unchanged.\n",
    )
    write(
        root / "acceptance" / (ac_id + ".md"),
        "# "
        + ac_id
        + "\n\nCovers: "
        + req_id
        + "\nKind: generated-test\n\n```gherkin\nGiven 1\nWhen it runs\nThen it returns 1\n```\n",
    )
    write(
        root / "constraints.md",
        "# Constraints\n\n- The component MUST finish within 1 second.\n",
    )
    write(root / "interface" / "library.md", library_text("run(x: int) -> int"))


def load_spec_linter():
    gen = next(
        p for p in Path(impact_analyzer.__file__).resolve().parents if p.name == "gen"
    )
    base = gen / "spec-linter"
    path = (
        base / "spec_linter.py"
        if (base / "spec_linter.py").is_file()
        else base / "spec_linter" / "__init__.py"
    )
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    return spec_linter


def find_graph_artifacts(repo):
    found = []
    for p in repo.rglob("*"):
        if ".git" in p.relative_to(repo).parts:
            continue
        if p.name in GRAPH_ARTIFACT_NAMES:
            found.append(p)
    return found


def test_ac_impact_009_graph_computed_from_component_md_without_precomputed_artifact(
    tmp_path, capsys
):
    repo = tmp_path

    # "Before" corpus: comp-foo depends_on comp-bar, declared only in
    # component.md frontmatter.
    write(
        repo / "specs" / "glossary.md",
        "# Glossary\n\n- **Fixture** — a test component.\n",
    )
    write_component(repo, "bar")
    write_component(repo, "foo", depends_on=["comp-bar"])

    git(repo, "init", "-q", "-b", "main")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "A")
    git(repo, "switch", "-q", "-c", "feature")

    # Changed state: comp-bar's interface changes in the working tree.
    write(
        repo / "specs" / "components" / "bar" / "interface" / "library.md",
        library_text("run(x: int, y: int) -> int"),
    )

    # No precomputed graph artifact exists anywhere in the repo.
    assert find_graph_artifacts(repo) == []

    # Precondition: the corpus lints clean.
    spec_linter = load_spec_linter()
    assert spec_linter.lint(None, repo).hard_failures == 0
    capsys.readouterr()

    # Still no precomputed graph artifact before the analyzer runs.
    assert find_graph_artifacts(repo) == []

    code = impact_analyzer.main(
        ["--changed", "comp-bar", "--repo-root", str(repo), "--format=json"]
    )
    out = capsys.readouterr().out

    assert code == 0, out
    report = json.loads(out)

    assert field(report, "precondition_error") is None
    impacted = field(report, "impacted")

    foo_entries = [e for e in impacted if field(e, "component_id") == "comp-foo"]
    assert len(foo_entries) == 1, impacted
    foo = foo_entries[0]
    assert field(foo, "reason") == "transitive-interface"
    assert field(foo, "via") == "comp-bar"