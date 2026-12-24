# hotdocs-criterion: sha256:cc3741b70da14063eb5107a50b318092b739325e8dcbf05ff6b063d6aeb74ebc
"""CS-ZERO-EDIT-001: a ratified spec change merges through the pipeline alone.

A synthetic, lint-clean, non-sealed component (realizing a capability the
test also writes under specs/product/) is committed as a human's spec merge.
The pipeline then runs: lint -> generation -> verification -> review packet
-> the pipeline's own merge commit. A stand-in model answers both the
generator and the test author, each in the reply form its prompt asks for.

The test checks that every gate passes, that no human commit touched
gen/<component>/ between the spec merge and the pipeline's merge commit, and
that gen/<component>/ holds only the files generation wrote and the
provenance manifest. A __pycache__ directory is ignored.
"""

import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

import agentic_generator
import component_gate_runner
import review_packet_builder


MODEL = "anthropic:claude-sonnet-5"
SLUG = "greeter"
COMPONENT_ID = "comp-" + SLUG
CAPABILITY_ID = "P-GREET"

HUMAN_NAME = "Spec Author"
HUMAN_EMAIL = "spec-author@example.invalid"
PIPELINE_NAME = "hotdocs-pipeline"
PIPELINE_EMAIL = "pipeline@hotdocs.invalid"

GENERATED_MODULE = (
    "def greet(name):\n"
    "    return \"Hello, \" + name + \"!\"\n"
)

AUTHORED_TEST = (
    "import greeter\n"
    "\n"
    "\n"
    "def test_greet_says_hello_by_name():\n"
    "    assert greeter.greet(\"Ada\") == \"Hello, Ada!\"\n"
    "\n"
    "\n"
    "def test_greet_says_hello_to_another_name():\n"
    "    assert greeter.greet(\"Bo\") == \"Hello, Bo!\"\n"
)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def maybe_field(value, name, default=None):
    if value is None:
        return default
    if isinstance(value, dict):
        return value.get(name, default)
    return getattr(value, name, default)


def load_module(path, module_name):
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def git(repo_root, *args):
    completed = subprocess.run(
        ["git", *args],
        cwd=str(repo_root),
        capture_output=True,
        text=True,
        check=True,
    )
    return completed.stdout


def commit_as(repo_root, name, email, message):
    git(
        repo_root,
        "-c", "user.name=" + name,
        "-c", "user.email=" + email,
        "-c", "commit.gpgsign=false",
        "commit", "--allow-empty", "-q", "-m", message,
    )
    return git(repo_root, "rev-parse", "HEAD").strip()


def build_corpus(repo_root):
    specs = repo_root / "specs"

    write(
        specs / "glossary.md",
        "# Glossary\n"
        "\n"
        "- **Greeting** - the text `greet` returns for a name.\n",
    )

    write(
        specs / "product" / (CAPABILITY_ID + ".md"),
        "---\n"
        "id: " + CAPABILITY_ID + "\n"
        "title: Greeting\n"
        "status: ratified\n"
        "last_ratified_commit: 0000000\n"
        "owners: [greet-team]\n"
        "---\n"
        "\n"
        "# Greeting\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A caller can greet someone by name.\n"
        "\n"
        "## Scope\n"
        "\n"
        "In scope: greeting one name. Out of scope: anything else.\n"
        "\n"
        "## Capability scenario\n"
        "\n"
        "### CS-GREET-001\n"
        "Covers: " + CAPABILITY_ID + "\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given the name \"Ada\"\n"
        "When greet is called with it\n"
        "Then the result is \"Hello, Ada!\"\n"
        "```\n",
    )

    comp = specs / "components" / SLUG
    write(
        comp / "component.md",
        "---\n"
        "id: " + COMPONENT_ID + "\n"
        "title: Greeter\n"
        "status: ratified\n"
        "last_ratified_commit: 0000000\n"
        "owners: [greet-team]\n"
        "depends_on: []\n"
        "realizes: [" + CAPABILITY_ID + "]\n"
        "---\n"
        "\n"
        "# Greeter\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Greets someone by name.\n",
    )
    write(
        comp / "constraints.md",
        "# Constraints\n"
        "\n"
        "Pure Python, standard library only, no I/O.\n",
    )
    write(
        comp / "requirements" / "R-GREET-001.md",
        "# R-GREET-001\n"
        "\n"
        "`greet(name)` MUST return the string `Hello, ` followed by `name` "
        "and then `!`, so `greet(\"Ada\")` is `Hello, Ada!`.\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n"
        "\n"
        "One module file, `greeter.py`, never a package.\n"
        "\n"
        "```\n"
        "greet(name: str) -> str\n"
        "```\n"
        "\n"
        "`greet` returns `Hello, <name>!`.\n",
    )
    write(
        comp / "acceptance" / "AC-GREET-001.md",
        "# AC-GREET-001\n"
        "\n"
        "Covers: R-GREET-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given the name \"Ada\"\n"
        "When greeter.greet is called with it\n"
        "Then the result is \"Hello, Ada!\"\n"
        "And for the name \"Bo\" the result is \"Hello, Bo!\"\n"
        "```\n",
    )

    write(repo_root / ".gitignore", "__pycache__/\n.hotdocs/\n")


GENERATOR_MARKER = re.compile(r"-----BEGIN FILE ([0-9a-f]{32}): ")
AUTHOR_MARKER = re.compile(r"-----BEGIN FILE ([0-9a-f]{32})-----")


def make_stand_in_model(log_path):
    """One backend that answers the generator and the test author, each in its own form."""

    def backend(prompt, model, **params):
        generator_match = GENERATOR_MARKER.search(prompt)
        if generator_match is not None:
            nonce = generator_match.group(1)
            text = (
                "-----BEGIN FILE " + nonce + ": greeter.py-----\n"
                + GENERATED_MODULE
                + "-----END FILE " + nonce + "-----\n"
                + "-----END REPLY " + nonce + "-----\n"
            )
            role = "generator"
        else:
            author_match = AUTHOR_MARKER.search(prompt)
            assert author_match is not None, "stand-in model got a prompt with no reply marker"
            nonce = author_match.group(1)
            text = (
                "-----BEGIN FILE " + nonce + "-----\n"
                + AUTHORED_TEST
                + "-----END FILE " + nonce + "-----\n"
            )
            role = "test-author"
        with open(log_path, "a", encoding="utf-8") as log:
            log.write(role + "\n")
        return {
            "text": text,
            "model": model,
            "backend": "stand-in",
            "model_call_error": None,
        }

    return backend


def files_under(directory):
    found = set()
    for path in directory.rglob("*"):
        rel = path.relative_to(directory)
        if "__pycache__" in rel.parts:
            continue
        if path.is_file():
            found.add(rel.as_posix())
    return found


def test_spec_change_merges_with_zero_human_edits_to_gen(tmp_path, monkeypatch):
    if shutil.which("git") is None:
        pytest.skip("git is required to observe commits between the spec merge and the pipeline merge")

    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    monkeypatch.chdir(repo_root)
    log_path = tmp_path / "model-calls.log"

    git(repo_root, "init", "-q")
    commit_as(repo_root, HUMAN_NAME, HUMAN_EMAIL, "root")

    # Given: a ratified, non-sealed, lint-clean component spec bundle.
    build_corpus(repo_root)

    gen_root = next(p for p in Path(agentic_generator.__file__).resolve().parents if p.name == "gen")
    base = gen_root / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec_linter = load_module(path, "spec_linter")
    assert spec_linter.lint(None, repo_root).hard_failures == 0

    # The human's spec change is merged.
    git(repo_root, "add", "-A")
    spec_merge = commit_as(repo_root, HUMAN_NAME, HUMAN_EMAIL, "Spec: add comp-greeter")

    # When: the pipeline generates and verifies the component.
    backend = make_stand_in_model(log_path)
    result = component_gate_runner.run_component_gates(
        COMPONENT_ID, repo_root, MODEL, 0, backend, max_attempts=3,
    )

    roles = log_path.read_text(encoding="utf-8").splitlines() if log_path.exists() else []
    assert "generator" in roles, "the generator never asked the stand-in model"
    assert "test-author" in roles, "the test author never asked the stand-in model"

    # Then: every gate passes.
    assert field(result, "blocked") is False, (
        "pipeline blocked: " + repr(field(result, "block_reason"))
        + " attempts=" + repr(field(result, "attempts"))
    )
    assert field(result, "block_reason") is None
    assert field(result, "model_call_error") is None
    verification = field(result, "verification")
    assert verification is not None
    assert field(verification, "overall") == "pass"
    criteria = field(verification, "criteria")
    ids = {field(c, "id"): field(c, "result") for c in criteria}
    assert ids.get("AC-GREET-001") == "pass"
    assert maybe_field(field(result, "license_scan"), "blocked") is not True
    assert maybe_field(field(result, "secret_scan"), "flagged") is not True
    assert field(result, "contradictions") == []

    # Review packet: built from the pipeline's own results.
    packet = review_packet_builder.build_review_packet([COMPONENT_ID, "R-GREET-001"], repo_root)
    assert COMPONENT_ID in field(packet, "regenerated_components")
    packet_report = field(packet, "verification_results")[COMPONENT_ID]
    assert field(packet_report, "overall") == "pass"
    flags = field(packet, "compliance_flags")
    for entry in field(flags, "license_scan"):
        if field(entry, "component_id") == COMPONENT_ID:
            assert maybe_field(field(entry, "result"), "blocked") is not True
    for entry in field(flags, "secret_scan"):
        assert field(entry, "component_id") != COMPONENT_ID

    # The pipeline's own merge commit.
    git(repo_root, "add", "-A")
    pipeline_merge = commit_as(repo_root, PIPELINE_NAME, PIPELINE_EMAIL, "Pipeline: merge comp-greeter")

    # Zero human-authored commits touch gen/<component>/ between the two merges.
    authors = git(
        repo_root, "log", "--format=%an <%ae>",
        spec_merge + ".." + pipeline_merge, "--", "gen/" + SLUG,
    ).splitlines()
    assert authors, "the pipeline's merge commit did not add gen/" + SLUG + "/"
    assert all(a == PIPELINE_NAME + " <" + PIPELINE_EMAIL + ">" for a in authors), authors

    # gen/<component>/ holds only what generation wrote, plus the provenance manifest.
    gen_dir = repo_root / "gen" / SLUG
    assert files_under(gen_dir) == {"greeter.py", ".provenance.json"}
    assert (gen_dir / "greeter.py").read_text(encoding="utf-8") == GENERATED_MODULE
    manifest = json.loads((gen_dir / ".provenance.json").read_text(encoding="utf-8"))
    assert isinstance(manifest, dict)
    assert manifest.get("provenance_hit") is False

    committed = {
        p for p in git(repo_root, "ls-tree", "-r", "--name-only", pipeline_merge, "--", "gen/" + SLUG).splitlines()
        if "__pycache__" not in p.split("/")
    }
    assert committed == {"gen/" + SLUG + "/greeter.py", "gen/" + SLUG + "/.provenance.json"}