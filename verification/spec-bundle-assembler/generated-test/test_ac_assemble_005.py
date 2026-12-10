# hotdocs-criterion: sha256:3a5ee09fabd9b1dbf41ccb80a6f379d8d8345f2dc8327aaa6cf272bef86db913
import importlib.util
import sys
from pathlib import Path

import pytest

import spec_bundle_assembler


def component_files(slug, depends_on="[]", extra_frontmatter="", purpose="Foo doubles a number."):
    """The files of one fixture component, keyed by path under repo_root."""
    upper = slug.upper()
    base = f"specs/components/{slug}/"
    return {
        base + "component.md": (
            "---\n"
            f"id: comp-{slug}\n"
            f"title: {slug.capitalize()}\n"
            "status: draft\n"
            "owners: [team-a]\n"
            "sealed: true\n"
            f"source_path: legacy/{slug}/\n"
            f"depends_on: {depends_on}\n"
            + extra_frontmatter +
            "---\n"
            "\n"
            f"# {slug.capitalize()}\n"
            "\n"
            "## Purpose\n"
            "\n"
            f"{purpose}\n"
        ),
        base + f"requirements/R-{upper}-001.md": (
            f"# R-{upper}-001\n"
            "\n"
            f"**R-{upper}-001** — `foo(x)` MUST return `2 * x`.\n"
        ),
        base + f"acceptance/AC-{upper}-001.md": (
            f"# AC-{upper}-001\n"
            "\n"
            f"Covers: R-{upper}-001\n"
            "Kind: generated-test\n"
            "\n"
            "```gherkin\n"
            "Given x = 2\n"
            "When foo(x) is called\n"
            "Then it returns 4\n"
            "```\n"
        ),
        base + "interface/library.md": "# Library\n\n```\nfoo(x: int) -> int\n```\n",
        base + "constraints.md": "# Constraints\n\nNone.\n",
    }


def write_fixture(repo_root, files):
    files = {"specs/glossary.md": "# Glossary\n\n- **Foo** — a test term.\n", **files}
    for rel, text in files.items():
        path = repo_root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def load_spec_linter():
    gen = next(p for p in Path(spec_bundle_assembler.__file__).resolve().parents if p.name == "gen")
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    return spec_linter


TARGET_COMPONENT_MD = "specs/components/foo/component.md"


def _norm(file_value):
    return "" if file_value is None else str(file_value).replace("\\", "/")


def _hard_fail_findings_in_component_md(spec_linter, repo_root):
    report = spec_linter.lint(None, repo_root)
    findings = list(field(report, "findings"))
    return [
        f for f in findings
        if field(f, "severity") == "fail" and _norm(field(f, "file")).endswith(TARGET_COMPONENT_MD)
    ]


def test_clean_fixture_assembles(tmp_path):
    """Sanity baseline: the lint-clean fixture assembles, so the failure below is the finding's doing."""
    repo_root = tmp_path
    write_fixture(repo_root, component_files("foo"))
    spec_linter = load_spec_linter()
    assert spec_linter.lint(None, repo_root).hard_failures == 0

    bundle = spec_bundle_assembler.assemble("comp-foo", repo_root)
    assert field(bundle, "component_id") == "comp-foo"


def test_hard_fail_in_target_component_md_refuses_assembly(tmp_path):
    repo_root = tmp_path
    # depends_on naming a component that does not exist is a hard-fail
    # finding reported against the target's own component.md.
    write_fixture(repo_root, component_files("foo", depends_on="[comp-missing]"))
    spec_linter = load_spec_linter()

    report = spec_linter.lint(None, repo_root)
    assert report.hard_failures >= 1
    in_component_md = _hard_fail_findings_in_component_md(spec_linter, repo_root)
    assert in_component_md, (
        "precondition: expected a fail-severity finding in " + TARGET_COMPONENT_MD
    )

    with pytest.raises(Exception) as excinfo:
        spec_bundle_assembler.assemble("comp-foo", repo_root)

    exc = excinfo.value
    assert type(exc).__name__ == "PreconditionFailure", (
        "expected PreconditionFailure, got " + type(exc).__name__ + ": " + str(exc)
    )
    expected_cls = getattr(spec_bundle_assembler, "PreconditionFailure", None)
    if expected_cls is not None:
        assert isinstance(exc, expected_cls)

    message = str(exc)
    assert message.startswith("corpus is not lint-clean: "), message
    assert TARGET_COMPONENT_MD in message, message


def test_hard_fail_in_target_component_md_cli_exits_1(tmp_path, capsys):
    repo_root = tmp_path
    write_fixture(repo_root, component_files("foo", depends_on="[comp-missing]"))
    spec_linter = load_spec_linter()
    assert _hard_fail_findings_in_component_md(spec_linter, repo_root)

    code = spec_bundle_assembler.main(
        ["comp-foo", "--repo-root=" + str(repo_root), "--format=json"]
    )
    captured = capsys.readouterr()
    assert code == 1
    # No bundle, partial or otherwise, is printed.
    assert '"spec_bundle_hash"' not in captured.out
    assert '"component_id"' not in captured.out