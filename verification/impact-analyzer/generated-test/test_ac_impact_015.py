# hotdocs-criterion: sha256:4b12eb9d5d67411625e29c5130f69b206748b2b0e748ea2743a853325b8ce11f
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import impact_analyzer


GIT_PREFIX = [
    "git",
    "-c",
    "user.name=hotdocs-test",
    "-c",
    "user.email=test@example.com",
    "-c",
    "commit.gpgsign=false",
]


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def git(repo, *args):
    subprocess.run(
        GIT_PREFIX + list(args),
        cwd=str(repo),
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def write_component(repo, slug):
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
        "---",
        "",
        "# " + title,
        "",
    ]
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
        lines.append("## " + section)
        lines.append("")
        lines.append("Text for " + section.lower() + ".")
        lines.append("")
    write(base / "component.md", "\n".join(lines))

    req_id = "R-" + upper + "-001"
    write(
        base / "requirements" / (req_id + ".md"),
        "# " + req_id + "\n\nThe component MUST return its input unchanged.\n",
    )
    ac_id = "AC-" + upper + "-001"
    write(
        base / "acceptance" / (ac_id + ".md"),
        "# " + ac_id + "\n\n"
        + "Covers: " + req_id + "\n"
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
    write(
        base / "interface" / "library.md",
        "# Library\n\n```\nrun(x: int) -> int\n```\n",
    )


def build_repo(repo):
    write(
        repo / "specs" / "glossary.md",
        "# Glossary\n\n- **Fixture** \u2014 a test component.\n",
    )
    write_component(repo, "foo")
    write_component(repo, "qux")
    git(repo, "init", "-q", "-b", "main")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "A")
    git(repo, "switch", "-q", "-c", "feature")


def assert_lint_clean(repo_root):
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
    assert spec_linter.lint(None, repo_root).hard_failures == 0


def test_ac_impact_015(tmp_path, capsys):
    repo = tmp_path
    build_repo(repo)
    assert_lint_clean(repo)
    r = str(repo)

    usage_cases = [
        ["--changed", "comp-foo", "--format", "text", "comp-qux", "--repo-root", r],
        ["--changed", "comp-foo", "-x", "--repo-root", r],
        ["--repo-root", r, "--changed"],
        ["--changed", "comp-foo", "--repo-root"],
        ["--changed", "comp-foo", "--format"],
        ["--changed", "comp-foo", "--format=yaml", "--repo-root", r],
    ]

    capsys.readouterr()
    for argv in usage_cases:
        code = impact_analyzer.main(list(argv))
        captured = capsys.readouterr()
        assert code == 2, (argv, code, captured.out, captured.err)
        assert captured.out == "", (argv, captured.out)
        err_lines = captured.err.splitlines()
        assert err_lines, (argv, captured.err)
        assert err_lines[0].startswith("usage error: "), (argv, captured.err)

    code = impact_analyzer.main(
        ["--changed", "comp-foo", "comp-qux", "--format", "json", "--repo-root", r]
    )
    captured = capsys.readouterr()
    assert code == 0, (code, captured.out, captured.err)
    doc = json.loads(captured.out)
    impacted = field(doc, "impacted")
    ids = [field(entry, "component_id") for entry in impacted]
    assert ids == ["comp-foo", "comp-qux"]