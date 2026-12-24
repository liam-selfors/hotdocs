# hotdocs-criterion: sha256:5f08b02ab0369a357fbf827ee8d5c40aaa712033ff10b66ccb480d01314149b5
"""CS-AMBIGUITY-001: a requirement with no covering acceptance criterion is a
fail-severity spec-linter finding, and the merge is blocked before
generation runs."""

import io
import json
import contextlib
from pathlib import Path

import spec_linter


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def component_md(requirement_ids):
    lines = [
        "---",
        "id: comp-foo",
        "title: Foo",
        "status: draft",
        "owners: [pipeline-team]",
        "depends_on: []",
        "realizes: []",
        "uses_var: []",
        "sealed: true",
        "source_path: legacy/foo/",
        "---",
        "",
        "# Foo",
        "",
        "## Purpose",
        "",
        "Foo returns a greeting for a given name.",
        "",
        "## Behavior",
        "",
    ]
    for rid in requirement_ids:
        lines.append("- `" + rid + "`: see `requirements/" + rid + ".md`.")
    lines.append("")
    return "\n".join(lines)


def requirement_md(rid, text):
    return "# " + rid + "\n\n" + text + "\n"


def acceptance_md(aid, rid):
    return (
        "# " + aid + "\n"
        "\n"
        "Covers: " + rid + "\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a name \"Ada\"\n"
        "When foo greets the name\n"
        "Then the greeting is \"Hello, Ada\"\n"
        "```\n"
    )


def build_clean_corpus(repo_root):
    write(
        repo_root / "specs" / "glossary.md",
        "# Glossary\n\n- **Greeting** — the text foo returns for a name.\n",
    )
    write(repo_root / "specs" / "components" / "foo" / "component.md",
          component_md(["R-FOO-001"]))
    write(
        repo_root / "specs" / "components" / "foo" / "requirements" / "R-FOO-001.md",
        requirement_md("R-FOO-001", "`foo(name)` MUST return `Hello, <name>`."),
    )
    write(
        repo_root / "specs" / "components" / "foo" / "acceptance" / "AC-FOO-001.md",
        acceptance_md("AC-FOO-001", "R-FOO-001"),
    )
    write(repo_root / "legacy" / "foo" / "foo.py",
          "def foo(name):\n    return 'Hello, ' + name\n")


def findings_of(report):
    return list(field(report, "findings"))


def test_uncovered_requirement_is_fail_finding_and_blocks_merge(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_clean_corpus(repo_root)

    # Precondition: the corpus is otherwise lint-clean.
    clean = spec_linter.lint(None, repo_root)
    assert field(clean, "hard_failures") == 0, [
        (field(f, "rule_id"), field(f, "file"), field(f, "message"))
        for f in findings_of(clean)
        if field(f, "severity") == "fail"
    ]
    baseline = {
        (field(f, "rule_id"), field(f, "file"), field(f, "message"))
        for f in findings_of(clean)
    }

    # The spec change: the Behavior section gains a requirement that no
    # acceptance criterion covers.
    write(repo_root / "specs" / "components" / "foo" / "component.md",
          component_md(["R-FOO-001", "R-FOO-002"]))
    write(
        repo_root / "specs" / "components" / "foo" / "requirements" / "R-FOO-002.md",
        requirement_md("R-FOO-002", "`foo(\"\")` MUST raise `ValueError`."),
    )

    report = spec_linter.lint(None, repo_root)
    assert field(report, "hard_failures") >= 1

    new_fail = [
        f for f in findings_of(report)
        if field(f, "severity") == "fail"
        and (field(f, "rule_id"), field(f, "file"), field(f, "message")) not in baseline
    ]
    assert new_fail, "no new fail-severity finding for the uncovered requirement"
    assert any(
        "R-FOO-002" in str(field(f, "file")) or "R-FOO-002" in str(field(f, "message"))
        for f in new_fail
    ), [(field(f, "rule_id"), field(f, "file"), field(f, "message")) for f in new_fail]

    # The merge gate: spec-linter's CLI exits 1 on a fail-severity finding.
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = spec_linter.main(["--repo-root=" + str(repo_root), "--format=json"])
    assert code == 1
    printed = json.loads(out.getvalue())
    assert printed["summary"]["hard_failures"] >= 1
    assert any(
        f["severity"] == "fail"
        and ("R-FOO-002" in str(f["file"]) or "R-FOO-002" in str(f["message"]))
        for f in printed["findings"]
    )

    # Blocked before generation runs: nothing was generated for the component.
    assert not (repo_root / "gen" / "foo").exists()
    assert not (repo_root / "verification" / "foo").exists()