# hotdocs-criterion: sha256:de66718c00154d3ba4905ceee2f9439ed96a836fe66ee8acc88c32e8bbb05cd7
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


def git(repo, *args):
    subprocess.run(GIT_PREFIX + list(args), cwd=str(repo), check=True,
                   capture_output=True)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def load_module(path, module_name):
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def load_spec_linter():
    gen = next(p for p in Path(impact_analyzer.__file__).resolve().parents
               if p.name == "gen")
    base = gen / "spec-linter"
    path = (base / "spec_linter.py" if (base / "spec_linter.py").is_file()
            else base / "spec_linter" / "__init__.py")
    return load_module(path, "spec_linter")


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def write_component(repo, slug, depends_on=None, signature="run(x: int) -> int"):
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
    if depends_on is not None:
        fm.append("depends_on: [" + ", ".join(depends_on) + "]")
    fm.append("---")
    body = ["", "# " + title]
    for section in ["Purpose", "Scope", "Definitions", "Behavior",
                    "Interfaces", "Acceptance criteria", "Open questions",
                    "Change log"]:
        body.extend(["", "## " + section, "", "Text for " + section.lower() + "."])
    write(root / "component.md", "\n".join(fm + body) + "\n")
    rid = "R-" + upper + "-001"
    write(root / "requirements" / (rid + ".md"),
          "# " + rid + "\n\nThe component MUST return its input unchanged.\n")
    acid = "AC-" + upper + "-001"
    write(root / "acceptance" / (acid + ".md"),
          "# " + acid + "\n\nCovers: " + rid + "\nKind: generated-test\n\n"
          "```gherkin\nGiven 1\nWhen it runs\nThen it returns 1\n```\n")
    write(root / "constraints.md",
          "# Constraints\n\n- The component MUST finish within 1 second.\n")
    write(root / "interface" / "library.md",
          "# Library\n\n```\n" + signature + "\n```\n")


def build_repo(repo):
    write(repo / "specs" / "glossary.md",
          "# Glossary\n\n- **Fixture** \u2014 a test component.\n")
    write_component(repo, "foo")
    # Dangling depends_on, unrelated to the changed id comp-foo.
    write_component(repo, "bar", depends_on=["comp-missing"])
    git(repo, "init", "-q", "-b", "main")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "A")
    git(repo, "switch", "-q", "-c", "feature")
    # Changed state: comp-foo's interface changes in the working tree.
    write_component(repo, "foo", signature="run(x: int, y: int) -> int")


def test_ac_impact_007_dangling_reference_fails_closed(tmp_path, capsys):
    repo = tmp_path
    build_repo(repo)

    # The fixture must really fail lint, so the precondition is meaningful.
    spec_linter = load_spec_linter()
    assert spec_linter.lint(None, repo).hard_failures >= 1

    capsys.readouterr()
    code = impact_analyzer.main(
        ["--changed", "comp-foo", "--repo-root", str(repo), "--format", "json"]
    )
    out = capsys.readouterr().out

    assert code == 1
    report = json.loads(out)
    assert field(report, "precondition_error") is not None
    assert field(report, "precondition_error") != ""
    assert field(report, "impacted") == []