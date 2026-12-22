# hotdocs-criterion: sha256:d503639cdbedc428d138d4d798fc6b2a78ce9805ba728b1f3e7e0ed8f6fd1981
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import impact_analyzer


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def load_module(path, module_name):
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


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
    path.write_text(text, encoding="utf-8")


def component_md(slug, depends_on=None, purpose_text="This component is a test fixture."):
    title = slug.capitalize()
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
    sections = [
        ("Purpose", purpose_text),
        ("Scope", "Only the fixture behavior."),
        ("Definitions", "None."),
        ("Behavior", "It returns its input."),
        ("Interfaces", "See the interface directory."),
        ("Acceptance criteria", "See the acceptance directory."),
        ("Open questions", "None."),
        ("Change log", "Initial version."),
    ]
    for name, text in sections:
        lines.append("")
        lines.append("## " + name)
        lines.append("")
        lines.append(text)
    return "\n".join(lines) + "\n"


def write_component(repo, slug, depends_on=None):
    upper = slug.upper()
    root = repo / "specs" / "components" / slug
    write(root / "component.md", component_md(slug, depends_on))
    rid = "R-" + upper + "-001"
    acid = "AC-" + upper + "-001"
    write(
        root / "requirements" / (rid + ".md"),
        "# " + rid + "\n\nThe component MUST return its input unchanged.\n",
    )
    write(
        root / "acceptance" / (acid + ".md"),
        "# " + acid + "\n\n"
        + "Covers: " + rid + "\n"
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


def assert_lint_clean(repo_root):
    gen = next(p for p in Path(impact_analyzer.__file__).resolve().parents if p.name == "gen")
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    assert spec_linter.lint(None, repo_root).hard_failures == 0


def test_ac_impact_002_internal_change_does_not_propagate(tmp_path, capsys):
    repo = tmp_path

    # "Before" corpus.
    write(repo / "specs" / "glossary.md", "# Glossary\n\n- **Fixture** — a test component.\n")
    write_component(repo, "foo")
    write_component(repo, "bar", depends_on=["comp-foo"])

    git(repo, "init", "-q", "-b", "main")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "A")
    git(repo, "switch", "-q", "-c", "feature")

    foo_root = repo / "specs" / "components" / "foo"
    interface_before = {
        p.relative_to(foo_root).as_posix(): p.read_bytes()
        for p in sorted((foo_root / "interface").rglob("*"))
        if p.is_file()
    }

    # Changed state: only comp-foo's component.md (Purpose text) changes.
    original = (foo_root / "component.md").read_text(encoding="utf-8")
    changed = component_md("foo", purpose_text="This component is a revised test fixture.")
    assert changed != original
    write(foo_root / "component.md", changed)

    # Every interface file of comp-foo is byte-identical to commit A.
    interface_after = {
        p.relative_to(foo_root).as_posix(): p.read_bytes()
        for p in sorted((foo_root / "interface").rglob("*"))
        if p.is_file()
    }
    assert interface_after == interface_before

    assert_lint_clean(repo)
    capsys.readouterr()

    code = impact_analyzer.main(
        ["--changed", "comp-foo", "--repo-root", str(repo), "--format=json"]
    )
    out = capsys.readouterr().out
    assert code == 0, out

    report = json.loads(out)
    assert field(report, "precondition_error") is None
    impacted = field(report, "impacted")

    by_id = {}
    for entry in impacted:
        by_id[field(entry, "component_id")] = entry

    assert "comp-foo" in by_id
    assert field(by_id["comp-foo"], "reason") == "direct"
    assert "comp-bar" not in by_id
    assert "bar" not in by_id