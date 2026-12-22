# hotdocs-criterion: sha256:7803c5b4e60edf1afc649ec07b537a0771a663c4150a01ea54f22cbc802e6bb4
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import impact_analyzer


VAR_ID = "VAR-CACHE-STORE-URL"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def git(repo, *args):
    cmd = [
        "git",
        "-c", "user.name=hotdocs-test",
        "-c", "user.email=test@example.com",
        "-c", "commit.gpgsign=false",
    ] + list(args)
    subprocess.run(cmd, cwd=str(repo), check=True, capture_output=True)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def component_md(slug, extra_lines):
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
    lines.extend(extra_lines)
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
        lines.append("The " + section.lower() + " of this fixture component.")
    return "\n".join(lines) + "\n"


def write_component(repo, slug, extra_lines):
    upper = slug.upper()
    root = repo / "specs" / "components" / slug
    write(root / "component.md", component_md(slug, extra_lines))
    write(
        root / "requirements" / ("R-" + upper + "-001.md"),
        "# R-" + upper + "-001\n\nThe component MUST return its input unchanged.\n",
    )
    write(
        root / "acceptance" / ("AC-" + upper + "-001.md"),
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
        root / "constraints.md",
        "# Constraints\n\n- The component MUST finish within 1 second.\n",
    )
    write(
        root / "interface" / "library.md",
        "# Library\n\n```\nrun(x: int) -> int\n```\n",
    )


def var_md(sentence):
    return (
        "---\n"
        + "id: " + VAR_ID + "\n"
        + "title: Cache Store URL\n"
        + "status: draft\n"
        + "owners: [test-team]\n"
        + "---\n"
        + "\n"
        + "# " + VAR_ID + "\n"
        + "\n"
        + sentence + "\n"
    )


def load_spec_linter():
    gen = next(p for p in Path(impact_analyzer.__file__).resolve().parents if p.name == "gen")
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    return spec_linter


def test_ac_impact_004(tmp_path, capsys):
    repo = tmp_path

    # Before corpus.
    write(
        repo / "specs" / "glossary.md",
        "# Glossary\n\n- **Fixture** — a test component.\n",
    )
    write(
        repo / "specs" / "vars" / (VAR_ID + ".md"),
        var_md("The URL of the cache store the cache manager MUST connect to."),
    )
    write_component(repo, "cache", ["uses_var: [" + VAR_ID + "]"])

    git(repo, "init", "-q", "-b", "main")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "A")
    git(repo, "switch", "-q", "-c", "feature")

    # Changed state: edit the var declaration in the working tree.
    write(
        repo / "specs" / "vars" / (VAR_ID + ".md"),
        var_md("The URL of the remote cache store the cache manager MUST connect to."),
    )

    # Precondition: the corpus lints clean.
    spec_linter = load_spec_linter()
    assert spec_linter.lint(None, repo).hard_failures == 0

    capsys.readouterr()
    code = impact_analyzer.main(
        ["--changed", VAR_ID, "--repo-root", str(repo), "--format=json"]
    )
    captured = capsys.readouterr()
    assert code == 0, captured.err

    report = json.loads(captured.out)
    assert field(report, "precondition_error") is None

    impacted = field(report, "impacted")
    matches = [e for e in impacted if field(e, "component_id") == "comp-cache"]
    assert len(matches) == 1, impacted
    entry = matches[0]
    assert field(entry, "reason") == "transitive-var"
    assert field(entry, "via") == VAR_ID