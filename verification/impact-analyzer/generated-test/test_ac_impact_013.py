# hotdocs-criterion: sha256:2f16f58ee30c3bd204c93e7fa82edb237b5d3371468d6dd8788d09bf94e7e5fd
import importlib.util
import subprocess
import sys
from pathlib import Path

import impact_analyzer


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _load_spec_linter():
    gen = next(p for p in Path(impact_analyzer.__file__).resolve().parents if p.name == "gen")
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    return spec_linter


def _assert_lint_clean(repo_root):
    spec_linter = _load_spec_linter()
    report = spec_linter.lint(None, repo_root)
    assert report.hard_failures == 0, report


def _git(repo, *args):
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


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def _component(repo, slug, depends_on=None, depends_on_guarantees=None, guarantees=None):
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
    if depends_on is not None:
        lines.append("depends_on: [" + ", ".join(depends_on) + "]")
    if depends_on_guarantees is not None:
        lines.append("depends_on_guarantees: [" + ", ".join(depends_on_guarantees) + "]")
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
        lines.append("Text for " + section.lower() + ".")
    _write(root / "component.md", "\n".join(lines) + "\n")

    rid = "R-" + upper + "-001"
    acid = "AC-" + upper + "-001"
    _write(
        root / "requirements" / (rid + ".md"),
        "# " + rid + "\n\nThe component MUST return its input unchanged.\n",
    )
    _write(
        root / "acceptance" / (acid + ".md"),
        "# " + acid + "\n\n"
        + "Covers: " + rid + "\n"
        + "Kind: generated-test\n\n"
        + "```gherkin\nGiven 1\nWhen it runs\nThen it returns 1\n```\n",
    )
    _write(
        root / "constraints.md",
        "# Constraints\n\n- The component MUST finish within 1 second.\n",
    )
    _write(
        root / "interface" / "library.md",
        "# Library\n\n```\nrun(x: int) -> int\n```\n",
    )
    for gid, sentence in (guarantees or []):
        _write(
            root / "interface" / "guarantees" / (gid + ".md"),
            "# " + gid + "\n\nThe component MUST " + sentence + "\n",
        )
    return root


def _entries(report):
    impacted = field(report, "impacted")
    out = []
    for e in impacted:
        out.append(
            (
                field(e, "component_id"),
                field(e, "reason"),
                field(e, "via"),
                field(e, "guarantee_ids"),
            )
        )
    return out


def test_ac_impact_013(tmp_path):
    repo = tmp_path
    _write(repo / "specs" / "glossary.md", "# Glossary\n\n- **Fixture** — a test component.\n")

    foo = _component(
        repo,
        "foo",
        guarantees=[
            ("G-FOO-001", "return a value."),
            ("G-FOO-002", "never raise."),
            ("G-FOO-003", "stay fast."),
        ],
    )
    gdir = foo / "interface" / "guarantees"
    _write(gdir / "README.md", "# Guarantees\n\nThis directory holds the guarantees.\n")
    _write(gdir / "notes.txt", "Some notes.\n")
    _write(
        gdir / "old" / "G-FOO-009.md",
        "# G-FOO-009\n\nThe component MUST keep old behavior.\n",
    )
    _component(repo, "qux", guarantees=[("G-QUX-001", "be stable.")])
    _component(
        repo,
        "bar",
        depends_on=["comp-foo", "comp-qux"],
        depends_on_guarantees=["G-QUX-001"],
    )

    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "A")
    _git(repo, "switch", "-q", "-c", "feature")

    # Change only non-guarantee files under interface/guarantees/.
    _write(gdir / "README.md", "# Guarantees\n\nThis directory holds the edited guarantees.\n")
    _write(gdir / "notes.txt", "Some edited notes.\n")
    _write(
        gdir / "old" / "G-FOO-009.md",
        "# G-FOO-009\n\nThe component MUST keep older behavior.\n",
    )

    _assert_lint_clean(repo)

    report = impact_analyzer.compute_blast_radius(["comp-foo"], repo)
    assert field(report, "precondition_error") is None
    entries = _entries(report)
    assert [(c, r) for (c, r, _, _) in entries] == [("comp-foo", "direct")]
    assert entries[0][2] is None

    # Now edit G-FOO-002 and delete G-FOO-003.
    _write(gdir / "G-FOO-002.md", "# G-FOO-002\n\nThe component MUST never crash.\n")
    (gdir / "G-FOO-003.md").unlink()

    _assert_lint_clean(repo)

    report = impact_analyzer.compute_blast_radius(["comp-foo"], repo)
    assert field(report, "precondition_error") is None
    entries = _entries(report)
    assert [(c, r) for (c, r, _, _) in entries] == [
        ("comp-foo", "direct"),
        ("comp-bar", "transitive-guarantee"),
    ]
    assert entries[0][2] is None
    assert entries[1][2] == "comp-foo"
    assert list(entries[1][3]) == ["G-FOO-002", "G-FOO-003"]