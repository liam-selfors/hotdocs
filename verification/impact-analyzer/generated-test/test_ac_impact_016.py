# hotdocs-criterion: sha256:3482d743ba0aa12a21ad0c83143fd5f0e711bfb3a3608a089ed6d071df6fe169
import importlib.util
import subprocess
import sys
from pathlib import Path

import impact_analyzer


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def load_spec_linter():
    gen = next(p for p in Path(impact_analyzer.__file__).resolve().parents if p.name == "gen")
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    return spec_linter


def git(repo, *args):
    subprocess.run(
        [
            "git",
            "-c", "user.name=hotdocs-test",
            "-c", "user.email=test@example.com",
            "-c", "commit.gpgsign=false",
        ]
        + list(args),
        cwd=str(repo),
        check=True,
        capture_output=True,
    )


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def write_component(repo, slug, depends_on=None):
    upper = slug.upper()
    title = slug.title()
    root = repo / "specs" / "components" / slug
    fm = [
        "---",
        "id: comp-" + slug,
        "title: " + title,
        "status: draft",
        "owners: [test-team]",
        "sealed: true",
        "source_path: legacy/" + slug + "/",
    ]
    if depends_on:
        fm.append("depends_on: [" + ", ".join(depends_on) + "]")
    fm.append("---")
    body = ["", "# " + title]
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
        body.extend(["", "## " + section, "", "Fixture text."])
    write(root / "component.md", "\n".join(fm + body) + "\n")
    write(
        root / "requirements" / ("R-" + upper + "-001.md"),
        "# R-" + upper + "-001\n\nThe component MUST return its input unchanged.\n",
    )
    write(
        root / "acceptance" / ("AC-" + upper + "-001.md"),
        "# AC-" + upper + "-001\n\n"
        "Covers: R-" + upper + "-001\n"
        "Kind: generated-test\n\n"
        "```gherkin\n"
        "Given 1\n"
        "When it runs\n"
        "Then it returns 1\n"
        "```\n",
    )
    write(
        root / "constraints.md",
        "# Constraints\n\n- The component MUST finish within 1 second.\n",
    )
    write(
        root / "interface" / "library.md",
        "# Library\n\n```\nrun(x: int) -> int\n```\n",
    )


def build_repo(repo):
    write(
        repo / "specs" / "glossary.md",
        "# Glossary\n\n- **Fixture** — a test component.\n",
    )
    write_component(repo, "foo")
    write_component(repo, "bar", depends_on=["comp-foo"])
    git(repo, "init", "-q", "-b", "main")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "A")
    git(repo, "switch", "-q", "-c", "feature")
    # Changed state: only R-FOO-001.md's text edited.
    write(
        repo / "specs" / "components" / "foo" / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n\nThe component MUST return its input unchanged, every time.\n",
    )


def entries(report):
    impacted = field(report, "impacted")
    return [
        {
            "component_id": field(e, "component_id"),
            "reason": field(e, "reason"),
            "via": field(e, "via"),
            "guarantee_ids": field(e, "guarantee_ids"),
        }
        for e in impacted
    ]


def test_ac_impact_016(tmp_path):
    repo = tmp_path
    build_repo(repo)

    spec_linter = load_spec_linter()
    assert spec_linter.lint(None, repo).hard_failures == 0

    expected = [
        {
            "component_id": "comp-foo",
            "reason": "direct",
            "via": None,
            "guarantee_ids": None,
        }
    ]

    first = impact_analyzer.compute_blast_radius(["R-FOO-001"], repo)
    assert field(first, "precondition_error") is None
    assert entries(first) == expected

    second = impact_analyzer.compute_blast_radius(["AC-FOO-001", "R-FOO-001"], repo)
    assert field(second, "precondition_error") is None
    assert entries(second) == expected

    third = impact_analyzer.compute_blast_radius(["R-NOPE-001"], repo)
    assert list(field(third, "impacted")) == []
    assert field(third, "precondition_error") is None