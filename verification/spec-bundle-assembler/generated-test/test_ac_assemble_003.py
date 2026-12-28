# hotdocs-criterion: sha256:8c40f6e97f9a3c208f0e812cf5798a84c372378f3769c7400d1df1b5a75dceab
import importlib.util
import sys
from pathlib import Path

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


VAR_BODY_LINES = [
    "# VAR-FOO-URL",
    "",
    "## Name",
    "",
    "Foo service URL, read as `VAR_FOO_URL`.",
    "",
    "## Type",
    "",
    "Type: url-string-zq7",
    "",
    "## Required",
    "",
    "Required: optional-mk4",
    "",
    "## Description",
    "",
    "The base URL foo calls to fetch doubling tables xv9.",
    "",
    "## Sensitivity",
    "",
    "Sensitivity: internal-pw2",
]


def test_ac_assemble_003_vars_holds_full_declaration(tmp_path, monkeypatch):
    monkeypatch.delenv("VAR_FOO_URL", raising=False)
    repo_root = tmp_path

    var_body = "\n".join(VAR_BODY_LINES) + "\n"
    var_doc = (
        "---\n"
        "id: VAR-FOO-URL\n"
        "title: Foo URL\n"
        "status: draft\n"
        "owners: [team-a]\n"
        "---\n"
        "\n"
        + var_body
    )

    files = component_files("foo", extra_frontmatter="uses_var: [VAR-FOO-URL]\n")
    files["specs/vars/VAR-FOO-URL.md"] = var_doc
    write_fixture(repo_root, files)

    spec_linter = load_spec_linter()
    assert spec_linter.lint(None, repo_root).hard_failures == 0

    bundle = spec_bundle_assembler.assemble("comp-foo", repo_root)

    vars_field = field(bundle, "vars")
    assert "VAR-FOO-URL" in vars_field, "vars lacks VAR-FOO-URL: " + repr(vars_field)
    content = vars_field["VAR-FOO-URL"]
    assert isinstance(content, str)

    # The full declaration content: every non-empty line of the body is present.
    for line in VAR_BODY_LINES:
        if line.strip():
            assert line.strip() in content, (
                "declaration line " + repr(line) + " missing from vars content " + repr(content)
            )

    # Name, type, required/optional, description and sensitivity are all there.
    for marker in ("url-string-zq7", "optional-mk4", "doubling tables xv9", "internal-pw2", "VAR_FOO_URL"):
        assert marker in content