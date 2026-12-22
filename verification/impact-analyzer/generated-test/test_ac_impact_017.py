# hotdocs-criterion: sha256:2449812b43db3d9090a363e986d470222cf5566068420819360b028257b1f70d
import importlib.util
import subprocess
import sys
from pathlib import Path

import impact_analyzer


def field(value, name):
    if isinstance(value, dict):
        return value.get(name)
    return getattr(value, name)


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


def write_component(repo, slug, depends_on_line=None):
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
    if depends_on_line is not None:
        fm.append(depends_on_line)
    fm.append("---")
    body = ["", "# " + title, ""]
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
        body.append("## " + section)
        body.append("")
        body.append("Text for " + section.lower() + ".")
        body.append("")
    write(root / "component.md", "\n".join(fm + body))
    rid = "R-" + upper + "-001"
    write(
        root / "requirements" / (rid + ".md"),
        "# " + rid + "\n\nThe component MUST return its input unchanged.\n",
    )
    acid = "AC-" + upper + "-001"
    write(
        root / "acceptance" / (acid + ".md"),
        "# " + acid + "\n\n"
        + "Covers: " + rid + "\n"
        + "Kind: generated-test\n\n"
        + "```gherkin\nGiven 1\nWhen it runs\nThen it returns 1\n```\n",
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
    write_component(repo, "app", 'depends_on: ["up:comp-foo"]')
    write_component(repo, "two", 'depends_on: ["up:comp-foo", comp-app]')
    write_component(repo, "other")
    write(
        repo / "gen" / "upstream-linker" / "upstream_linker.py",
        "def check(repo_root):\n    return []\n",
    )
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


def entries(report):
    out = []
    for e in field(report, "impacted"):
        out.append(
            {
                "component_id": field(e, "component_id"),
                "reason": field(e, "reason"),
                "via": field(e, "via"),
                "guarantee_ids": field(e, "guarantee_ids"),
            }
        )
    return out


def test_ac_impact_017(tmp_path):
    repo = tmp_path
    build_repo(repo)
    assert_lint_clean(repo)

    report = impact_analyzer.compute_blast_radius(["up:comp-foo"], repo)
    assert field(report, "precondition_error") is None
    assert entries(report) == [
        {
            "component_id": "comp-app",
            "reason": "transitive-interface",
            "via": "up:comp-foo",
            "guarantee_ids": None,
        },
        {
            "component_id": "comp-two",
            "reason": "transitive-interface",
            "via": "up:comp-foo",
            "guarantee_ids": None,
        },
    ]

    report = impact_analyzer.compute_blast_radius(["up:comp-zzz"], repo)
    assert field(report, "precondition_error") is None
    assert list(field(report, "impacted")) == []

    report = impact_analyzer.compute_blast_radius(["comp-app", "up:comp-foo"], repo)
    assert field(report, "precondition_error") is None
    got = entries(report)
    assert [(e["component_id"], e["reason"], e["via"]) for e in got] == [
        ("comp-app", "direct", None),
        ("comp-two", "transitive-interface", "up:comp-foo"),
    ]

    report = impact_analyzer.compute_blast_radius(["comp-other"], repo)
    assert field(report, "precondition_error") is None
    got = entries(report)
    assert [(e["component_id"], e["reason"], e["via"]) for e in got] == [
        ("comp-other", "direct", None),
    ]
    for e in got:
        assert e["component_id"] != "up:comp-foo"
        assert e["via"] != "up:comp-foo"