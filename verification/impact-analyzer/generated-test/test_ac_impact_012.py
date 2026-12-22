# hotdocs-criterion: sha256:d92cce35a73037f990c26381d0bcc847161fe98389c3e35b24188447f3ccba07
import importlib.util
import json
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
    comp_dir = repo / "specs" / "components" / slug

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
        body.append("")
        body.append("## " + section)
        body.append("")
        body.append("Fixture text for " + section.lower() + ".")
    write(comp_dir / "component.md", "\n".join(fm + body) + "\n")

    write(
        comp_dir / "requirements" / ("R-" + upper + "-001.md"),
        "# R-" + upper + "-001\n\nThe component MUST return its input unchanged.\n",
    )
    write(
        comp_dir / "acceptance" / ("AC-" + upper + "-001.md"),
        "# AC-" + upper + "-001\n\n"
        + "Covers: R-" + upper + "-001\n"
        + "Kind: generated-test\n\n"
        + "```gherkin\nGiven 1\nWhen it runs\nThen it returns 1\n```\n",
    )
    write(
        comp_dir / "constraints.md",
        "# Constraints\n\n- The component MUST finish within 1 second.\n",
    )
    write(
        comp_dir / "interface" / "library.md",
        "# Library\n\n```\nrun(x: int) -> int\n```\n",
    )


def test_ac_impact_012(tmp_path, capsys, monkeypatch):
    repo = tmp_path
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

    spec_linter = load_spec_linter()
    assert spec_linter.lint(None, repo).hard_failures == 0

    monkeypatch.chdir(repo / "specs")

    code = impact_analyzer.main(["--changed", "comp-foo", "--format=json"])
    captured = capsys.readouterr()

    assert code == 0, captured.err
    report = json.loads(captured.out)
    assert field(report, "precondition_error") is None
    impacted = field(report, "impacted")
    foo = [e for e in impacted if field(e, "component_id") == "comp-foo"]
    assert len(foo) == 1
    assert field(foo[0], "reason") == "direct"