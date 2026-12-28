# hotdocs-criterion: sha256:a0681318eb45150dd6381bb2315ae1fcd02f650b4ea9d90da555175f163eda12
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


def lint_clean(repo_root):
    gen = next(p for p in Path(spec_bundle_assembler.__file__).resolve().parents if p.name == "gen")
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    assert spec_linter.lint(None, repo_root).hard_failures == 0


def build(repo_root):
    files = dict(component_files("foo"))
    files.update(component_files("baz", depends_on="[comp-foo]"))
    write_fixture(repo_root, files)
    lint_clean(repo_root)


ACC = Path("specs") / "components" / "foo" / "acceptance"


def append_line(repo_root):
    path = repo_root / ACC / "AC-FOO-001.md"
    with open(path, "a", encoding="utf-8") as fh:
        fh.write("And nothing else.\n")


def add_criterion(repo_root):
    src = (repo_root / ACC / "AC-FOO-001.md").read_text(encoding="utf-8")
    (repo_root / ACC / "AC-FOO-099.md").write_text(
        src.replace("AC-FOO-001", "AC-FOO-099"), encoding="utf-8"
    )


def snapshot(bundle):
    parts = field(bundle, "spec_bundle_parts")
    return {
        "hash": field(bundle, "spec_bundle_hash"),
        "spec_part": parts["spec"],
        "dep_part": parts["dependency_code"],
        "spec": field(bundle, "spec"),
        "interface": field(bundle, "interface"),
        "constraints": field(bundle, "constraints"),
    }


def test_ac_assemble_027_criteria_edits_change_target_hash(tmp_path):
    for name, edit in (("append", append_line), ("add", add_criterion)):
        repo_root = tmp_path / name
        build(repo_root)
        before = snapshot(spec_bundle_assembler.assemble("comp-foo", repo_root))
        edit(repo_root)
        lint_clean(repo_root)
        after = snapshot(spec_bundle_assembler.assemble("comp-foo", repo_root))

        assert after["hash"] != before["hash"], name
        assert after["spec_part"] != before["spec_part"], name
        assert after["dep_part"] == before["dep_part"], name
        assert after["spec"] == before["spec"], name
        assert after["interface"] == before["interface"], name
        assert after["constraints"] == before["constraints"], name
        assert "And nothing else." not in after["spec"]
        assert "AC-FOO-099" not in after["spec"]


def test_ac_assemble_027_dependency_criteria_not_hashed(tmp_path):
    repo_root = tmp_path / "dep"
    build(repo_root)
    before = field(spec_bundle_assembler.assemble("comp-baz", repo_root), "spec_bundle_hash")
    append_line(repo_root)
    lint_clean(repo_root)
    after = field(spec_bundle_assembler.assemble("comp-baz", repo_root), "spec_bundle_hash")
    assert after == before