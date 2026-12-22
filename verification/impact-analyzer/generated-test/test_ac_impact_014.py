# hotdocs-criterion: sha256:3eaa6d8e8dcf45541ad8ce9784e5e83bf0a590e1cedf1d9abaa3a342df00df97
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


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def git(repo, *args):
    subprocess.run(GIT_PREFIX + list(args), cwd=str(repo), check=True,
                   stdout=subprocess.PIPE, stderr=subprocess.PIPE)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def flow_list(items):
    return "[" + ", ".join(items) + "]"


def component_md(slug, depends_on=None):
    title = slug.title()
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
        lines.append("depends_on: " + flow_list(depends_on))
    lines.append("---")
    lines.append("")
    lines.append("# " + title)
    for section in SECTIONS:
        lines.append("")
        lines.append("## " + section)
        lines.append("")
        lines.append("Text for " + section.lower() + ".")
    return "\n".join(lines) + "\n"


def library_md(signature):
    return "# Library\n\n```\n" + signature + "\n```\n"


def guarantee_md(gid, sentence):
    return "# " + gid + "\n\nThe component MUST " + sentence + "\n"


def write_component(repo, slug, depends_on=None, guarantees=None):
    upper = slug.upper()
    base = repo / "specs" / "components" / slug
    write(base / "component.md", component_md(slug, depends_on))
    rid = "R-" + upper + "-001"
    write(base / "requirements" / (rid + ".md"),
          "# " + rid + "\n\nThe component MUST return its input unchanged.\n")
    acid = "AC-" + upper + "-001"
    write(base / "acceptance" / (acid + ".md"),
          "# " + acid + "\n\n"
          + "Covers: " + rid + "\n"
          + "Kind: generated-test\n\n"
          + "```gherkin\n"
          + "Given 1\n"
          + "When it runs\n"
          + "Then it returns 1\n"
          + "```\n")
    write(base / "constraints.md",
          "# Constraints\n\n- The component MUST finish within 1 second.\n")
    write(base / "interface" / "library.md", library_md("run(x: int) -> int"))
    for gid, sentence in (guarantees or []):
        write(base / "interface" / "guarantees" / (gid + ".md"),
              guarantee_md(gid, sentence))


def build_fixture(repo):
    write(repo / "specs" / "glossary.md",
          "# Glossary\n\n- **Fixture** — a test component.\n")
    write_component(repo, "foo")
    write_component(repo, "qux", guarantees=[
        ("G-QUX-001", "return a value."),
        ("G-QUX-002", "finish without error."),
    ])
    write_component(repo, "bar", depends_on=["comp-foo", "comp-qux"])
    write_component(repo, "baz", depends_on=["comp-qux"])

    git(repo, "init", "-q", "-b", "main")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "A")
    git(repo, "switch", "-q", "-c", "feature")

    comps = repo / "specs" / "components"
    write(comps / "foo" / "interface" / "library.md",
          library_md("run(x: int, y: int) -> int"))
    write(comps / "qux" / "interface" / "guarantees" / "G-QUX-001.md",
          guarantee_md("G-QUX-001", "return an integer value."))
    write(comps / "qux" / "interface" / "guarantees" / "G-QUX-002.md",
          guarantee_md("G-QUX-002", "finish without raising any error."))


def load_spec_linter():
    gen = next(p for p in Path(impact_analyzer.__file__).resolve().parents if p.name == "gen")
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    return spec_linter


EXPECTED = (
    "comp-foo\tdirect\n"
    "comp-qux\tdirect\n"
    "comp-bar\ttransitive-interface\tvia comp-foo\n"
    "comp-baz\ttransitive-guarantee\tvia comp-qux\tG-QUX-001,G-QUX-002\n"
)


def test_ac_impact_014_text_output_and_arg_forms(tmp_path, capsys):
    repo = tmp_path
    build_fixture(repo)

    spec_linter = load_spec_linter()
    assert spec_linter.lint(None, repo).hard_failures == 0
    capsys.readouterr()

    code = impact_analyzer.main(
        ["--changed", "comp-foo", "comp-qux", "--repo-root", str(repo)])
    out, err = capsys.readouterr()
    assert code == 0
    assert err == ""
    assert out == EXPECTED

    code = impact_analyzer.main(
        ["--changed=comp-qux", "--changed", "comp-foo",
         "--repo-root=" + str(repo), "--format", "text"])
    out, err = capsys.readouterr()
    assert code == 0
    assert out == EXPECTED


def test_ac_impact_014_precondition_error(tmp_path, capsys):
    repo = tmp_path
    build_fixture(repo)
    write(repo / "specs" / "components" / "baz" / "component.md",
          component_md("baz", depends_on=["comp-qux", "comp-missing"]))
    capsys.readouterr()

    code = impact_analyzer.main(
        ["--changed", "comp-foo", "--repo-root", str(repo)])
    out, err = capsys.readouterr()
    assert code == 1
    lines = out.splitlines()
    assert len(lines) == 1
    assert lines[0].startswith("precondition error: ")

    code = impact_analyzer.main(
        ["--changed", "comp-foo", "--repo-root", str(repo), "--format=json"])
    out, err = capsys.readouterr()
    assert code == 1
    report = json.loads(out)
    assert field(report, "impacted") == []
    pe = field(report, "precondition_error")
    assert pe is not None
    assert isinstance(pe, str)