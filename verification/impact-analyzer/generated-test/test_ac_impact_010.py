# hotdocs-criterion: sha256:43fdcf5befebf6eae4d6d44e53986017ded07a2f69dc6bc961f817c0eabc0429
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import impact_analyzer


GIT_PREFIX = [
    "git",
    "-c", "user.name=hotdocs-test",
    "-c", "user.email=test@example.com",
    "-c", "commit.gpgsign=false",
]

LIBRARY_BEFORE = "# Library\n\n```\nrun(x: int) -> int\n```\n"
LIBRARY_AFTER = "# Library\n\n```\nrun(x: int, y: int) -> int\n```\n"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def git(repo, *args):
    result = subprocess.run(
        GIT_PREFIX + list(args),
        cwd=str(repo),
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout.strip()


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def write_component(repo, slug, depends_on=None):
    upper = slug.upper()
    title = slug.title()
    base = repo / "specs" / "components" / slug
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
    for section in [
        "Purpose",
        "Scope",
        "Definitions",
        "Behavior",
        "Interfaces",
        "Acceptance criteria",
        "Open questions",
        "Change log",
    ]:
        lines.append("")
        lines.append("## " + section)
        lines.append("")
        lines.append("Fixture text for " + section.lower() + ".")
    write(base / "component.md", "\n".join(lines) + "\n")

    write(
        base / "requirements" / ("R-" + upper + "-001.md"),
        "# R-" + upper + "-001\n\nThe component MUST return its input unchanged.\n",
    )
    write(
        base / "acceptance" / ("AC-" + upper + "-001.md"),
        "# AC-" + upper + "-001\n\n"
        + "Covers: R-" + upper + "-001\n"
        + "Kind: generated-test\n\n"
        + "```gherkin\n"
        + "Given 1\n"
        + "When it runs\n"
        + "Then it returns 1\n"
        + "```\n",
    )
    write(
        base / "constraints.md",
        "# Constraints\n\n- The component MUST finish within 1 second.\n",
    )
    write(base / "interface" / "library.md", LIBRARY_BEFORE)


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


def build_repo(repo):
    # Commit A on main: the "before" corpus.
    write(repo / "specs" / "glossary.md", "# Glossary\n\n- **Fixture** — a test component.\n")
    write_component(repo, "foo")
    write_component(repo, "bar", depends_on=["comp-foo"])
    git(repo, "init", "-q", "-b", "main")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "A")
    commit_a = git(repo, "rev-parse", "HEAD")

    # Feature branch forked from A.
    git(repo, "switch", "-q", "-c", "feature")

    # Commit B: changes comp-foo's interface/library.md.
    write(repo / "specs" / "components" / "foo" / "interface" / "library.md", LIBRARY_AFTER)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "B")
    commit_b = git(repo, "rev-parse", "HEAD")

    # Commit C: changes something unrelated; library.md is untouched between B and C.
    write(repo / "notes.txt", "An unrelated change in commit C.\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "C")
    commit_c = git(repo, "rev-parse", "HEAD")

    return commit_a, commit_b, commit_c


def test_ac_impact_010_prior_commit_is_merge_base_not_head_parent(tmp_path, capsys):
    repo = tmp_path
    commit_a, commit_b, commit_c = build_repo(repo)

    # Sanity-check the fixture's history shape.
    lib_rel = "specs/components/foo/interface/library.md"
    assert git(repo, "rev-parse", "HEAD~1") == commit_b
    assert git(repo, "merge-base", "HEAD", "main") == commit_a
    assert git(repo, "diff", "--name-only", commit_b, commit_c, "--", lib_rel) == ""
    assert git(repo, "diff", "--name-only", commit_a, commit_c, "--", lib_rel) == lib_rel
    assert git(repo, "status", "--porcelain") == ""

    # The analyzer's precondition: the corpus lints clean.
    spec_linter = load_spec_linter()
    assert spec_linter.lint(None, repo).hard_failures == 0

    # Library interface.
    report = impact_analyzer.compute_blast_radius(["comp-foo"], repo)
    assert field(report, "precondition_error") is None
    impacted = field(report, "impacted")
    by_id = {field(entry, "component_id"): entry for entry in impacted}
    assert "comp-bar" in by_id, by_id
    bar = by_id["comp-bar"]
    assert field(bar, "reason") == "transitive-interface"
    assert field(bar, "via") == "comp-foo"

    # CLI, JSON output.
    capsys.readouterr()
    code = impact_analyzer.main(
        ["--changed", "comp-foo", "--repo-root", str(repo), "--format=json"]
    )
    out = capsys.readouterr().out
    assert code == 0, out
    data = json.loads(out)
    assert data["precondition_error"] is None
    cli_by_id = {entry["component_id"]: entry for entry in data["impacted"]}
    assert "comp-bar" in cli_by_id, data
    assert cli_by_id["comp-bar"]["reason"] == "transitive-interface"
    assert cli_by_id["comp-bar"]["via"] == "comp-foo"