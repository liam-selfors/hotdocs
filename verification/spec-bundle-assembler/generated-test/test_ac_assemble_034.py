# hotdocs-criterion: sha256:d9292074e2c23beb16bf7f21da694809546fc9e8c6e6094de647b507088fe926
import hashlib
import importlib.util
import json
import re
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


def assert_lint_clean(repo_root):
    gen = next(p for p in Path(spec_bundle_assembler.__file__).resolve().parents if p.name == "gen")
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    assert spec_linter.lint(None, repo_root).hard_failures == 0


SHARED_PATH = "specs/architecture/shared.md"
TESTING_PATH = "specs/components/foo/testing.md"


def shared_text(line):
    return (
        "---\n"
        "id: arch-shared\n"
        "title: Shared\n"
        "status: draft\n"
        "owners: [team-a]\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Shared\n"
        "\n"
        + line + "\n"
    )


TESTING_TEXT = "Uses: `specs/architecture/shared.md`\n\nBuild x with an int.\n"


def build_corpus(repo_root, with_testing=True):
    files = component_files("foo")
    files[SHARED_PATH] = shared_text("One.")
    if with_testing:
        files[TESTING_PATH] = TESTING_TEXT
    write_fixture(repo_root, files)


HASH_RE = re.compile(r"^sha256:[0-9a-f]{64}$")


def test_ac_assemble_034_testing_hash_and_headers(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_corpus(repo_root)
    assert_lint_clean(repo_root)

    b = spec_bundle_assembler.assemble("comp-foo", repo_root)
    h1 = field(b, "testing_hash")
    assert isinstance(h1, str)
    assert HASH_RE.match(h1), h1

    shared = repo_root / SHARED_PATH
    original = shared.read_text(encoding="utf-8")
    changed = original.replace("One.", "Two.")
    assert changed != original
    shared.write_text(changed, encoding="utf-8")
    assert_lint_clean(repo_root)

    b2 = spec_bundle_assembler.assemble("comp-foo", repo_root)
    h2 = field(b2, "testing_hash")
    assert HASH_RE.match(h2), h2
    assert h2 != h1
    assert field(b2, "spec_bundle_hash") == field(b, "spec_bundle_hash")
    assert dict(field(b2, "spec_bundle_parts")) == dict(field(b, "spec_bundle_parts"))

    headers = spec_bundle_assembler.criterion_headers("comp-foo", repo_root)
    assert isinstance(headers, dict)
    assert set(headers.keys()) == {"AC-FOO-001"}

    cb = spec_bundle_assembler.assemble_criterion("comp-foo", "AC-FOO-001", repo_root)
    payload = json.dumps(
        {
            "criterion_text": field(cb, "criterion_text"),
            "requirement_text": field(cb, "requirement_text"),
            "interface": field(cb, "interface"),
            "glossary": field(cb, "glossary"),
            "testing": field(cb, "testing"),
        },
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    expected = "# hotdocs-criterion: sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()
    assert headers["AC-FOO-001"] == expected


def test_ac_assemble_034_no_testing_md_is_empty_stream_digest(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_corpus(repo_root, with_testing=False)
    assert not (repo_root / TESTING_PATH).exists()
    assert_lint_clean(repo_root)

    b = spec_bundle_assembler.assemble("comp-foo", repo_root)
    assert field(b, "testing_hash") == "sha256:" + hashlib.sha256(b"").hexdigest()