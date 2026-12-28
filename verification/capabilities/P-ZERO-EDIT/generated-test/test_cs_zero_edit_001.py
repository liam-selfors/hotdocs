# hotdocs-criterion: sha256:0a5f3bb6dfdd77b278672376018e68fbb5a2aa42ebe17dba13ffa11fe1f7e377
"""CS-ZERO-EDIT-001: a ratified spec change merged through the pipeline
(lint -> generation -> verification -> review packet -> merge) leaves
gen/<component>/ holding only what generation wrote plus the provenance
manifest, with no human-authored commit touching gen/<component>/ between
the spec merge and the pipeline's own merge commit."""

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


SLUG = "calc-tools"
COMPONENT_ID = "comp-" + SLUG
MODULE = "calc_tools"
CAPABILITY_ID = "P-CALC-ADD"
MODEL = "anthropic:claude-sonnet-5"

HUMAN_NAME = "Spec Author"
HUMAN_EMAIL = "spec-author@example.invalid"
PIPELINE_NAME = "hotdocs-pipeline"
PIPELINE_EMAIL = "pipeline@example.invalid"

GENERATED_SOURCE = (
    "def add(a: int, b: int) -> int:\n"
    "    return a + b\n"
)

AUTHORED_TEST_SOURCE = (
    "import calc_tools\n"
    "\n"
    "\n"
    "def test_add_returns_the_sum():\n"
    "    assert calc_tools.add(2, 3) == 5\n"
    "    assert calc_tools.add(-4, 1) == -3\n"
    "    assert calc_tools.add(0, 7) == 7\n"
    "    assert calc_tools.add(10, -10) == 0\n"
)

GEN_MARKER_RE = re.compile(r"-----BEGIN FILE ([0-9a-f]+): ")
TEST_MARKER_RE = re.compile(r"-----BEGIN FILE ([0-9a-f]+)-----")


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def load_module(path, module_name):
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def load_spec_linter():
    gen = next(p for p in Path(agentic_generator.__file__).resolve().parents if p.name == "gen")
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    return spec_linter


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_corpus(repo_root):
    comp = repo_root / "specs" / "components" / SLUG

    write(
        repo_root / "specs" / "glossary.md",
        "# Glossary\n"
        "\n"
        "- **Sum** — the result of adding two integers.\n",
    )

    write(
        comp / "component.md",
        "---\n"
        "id: " + COMPONENT_ID + "\n"
        "title: Calc Tools\n"
        "status: ratified\n"
        "last_ratified_commit: 0000000\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "realizes: [" + CAPABILITY_ID + "]\n"
        "---\n"
        "\n"
        "# Calc Tools\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Adds two integers and returns their sum.\n"
        "\n"
        "## Scope\n"
        "\n"
        "In scope: integer addition. Out of scope: every other operation.\n",
    )

    write(
        comp / "requirements" / "R-CALC-001.md",
        "# R-CALC-001\n"
        "\n"
        "`add(a, b)` MUST return the sum of the integers `a` and `b`.\n",
    )

    write(
        comp / "interface" / "library.md",
        "# Library\n"
        "\n"
        "One module file, `calc_tools.py`, never a package.\n"
        "\n"
        "```\n"
        "add(a: int, b: int) -> int\n"
        "```\n"
        "\n"
        "`add` returns `a + b`.\n",
    )

    write(
        comp / "constraints.md",
        "# Constraints\n"
        "\n"
        "Pure Python, standard library only.\n",
    )

    write(
        comp / "acceptance" / "AC-CALC-001.md",
        "# AC-CALC-001\n"
        "\n"
        "Covers: R-CALC-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given the integers 2 and 3\n"
        "When add(2, 3) is called\n"
        "Then it returns 5\n"
        "```\n",
    )

    write(
        repo_root / "specs" / "product" / (CAPABILITY_ID + ".md"),
        "---\n"
        "id: " + CAPABILITY_ID + "\n"
        "title: Integer Addition\n"
        "status: ratified\n"
        "last_ratified_commit: 0000000\n"
        "owners: [pipeline-team]\n"
        "---\n"
        "\n"
        "# Integer Addition\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A caller can add two integers.\n"
        "\n"
        "## Scope\n"
        "\n"
        "In scope: integer addition.\n"
        "\n"
        "## Capability scenario\n"
        "\n"
        "### CS-CALC-ADD-001\n"
        "Covers: " + CAPABILITY_ID + "\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given the integers 2 and 3\n"
        "When add(2, 3) is called\n"
        "Then it returns 5\n"
        "```\n",
    )


def git(repo_root, *args, name=None, email=None):
    cmd = [
        "git",
        "-c", "commit.gpgsign=false",
        "-c", "tag.gpgsign=false",
        "-c", "core.hooksPath=/dev/null",
        "-c", "init.defaultBranch=main",
    ]
    if name is not None:
        cmd += ["-c", "user.name=" + name, "-c", "user.email=" + email]
    cmd += list(args)
    env = dict(os.environ)
    if name is not None:
        env["GIT_AUTHOR_NAME"] = name
        env["GIT_AUTHOR_EMAIL"] = email
        env["GIT_COMMITTER_NAME"] = name
        env["GIT_COMMITTER_EMAIL"] = email
    proc = subprocess.run(cmd, cwd=str(repo_root), capture_output=True, text=True, env=env)
    assert proc.returncode == 0, "git " + " ".join(args) + " failed: " + proc.stderr
    return proc.stdout


def make_backend(log_path):
    def backend(prompt, model, **params):
        match = GEN_MARKER_RE.search(prompt)
        if match:
            kind = "generator"
            nonce = match.group(1)
            text = (
                "-----BEGIN FILE " + nonce + ": " + MODULE + ".py-----\n"
                + GENERATED_SOURCE
                + "-----END FILE " + nonce + "-----\n"
                + "-----END REPLY " + nonce + "-----\n"
            )
        else:
            match = TEST_MARKER_RE.search(prompt)
            if match:
                kind = "test_author"
                nonce = match.group(1)
                text = (
                    "-----BEGIN FILE " + nonce + "-----\n"
                    + AUTHORED_TEST_SOURCE
                    + "-----END FILE " + nonce + "-----\n"
                )
            else:
                kind = "unknown"
                text = None
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write(kind + "\n")
        if text is None:
            return {
                "text": None,
                "model": model,
                "backend": "stand-in",
                "model_call_error": {"category": "network", "message": "stand-in did not recognize the prompt"},
            }
        return {"text": text, "model": model, "backend": "stand-in", "model_call_error": None}

    return backend


def gen_files_on_disk(repo_root):
    base = repo_root / "gen" / SLUG
    found = set()
    for path in base.rglob("*"):
        rel = path.relative_to(base)
        if "__pycache__" in rel.parts:
            continue
        if path.is_file():
            found.add(rel.as_posix())
    return found


def test_cs_zero_edit_001_pipeline_merges_with_zero_human_edits(tmp_path, monkeypatch):
    if shutil.which("git") is None:
        pytest.skip("git is not installed")

    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)

    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "model-calls.log"

    # The spec change, merged by a human.
    git(repo_root, "init")
    git(repo_root, "checkout", "-b", "main")
    build_corpus(repo_root)
    git(repo_root, "add", "-A")
    git(repo_root, "commit", "-m", "Spec: add calc-tools", name=HUMAN_NAME, email=HUMAN_EMAIL)
    spec_merge = git(repo_root, "rev-parse", "HEAD").strip()

    # Lint.
    spec_linter = load_spec_linter()
    assert spec_linter.lint(None, repo_root).hard_failures == 0

    # Generation and verification.
    backend = make_backend(log_path)
    result = component_gate_runner.run_component_gates(
        COMPONENT_ID, repo_root, MODEL, 0, backend, mode="single", max_attempts=3,
    )

    calls = log_path.read_text(encoding="utf-8").splitlines() if log_path.exists() else []
    assert "generator" in calls, calls
    assert "test_author" in calls, calls
    assert "unknown" not in calls, calls

    assert field(result, "blocked") is False, result
    assert field(result, "block_reason") is None, result
    assert field(result, "model_call_error") is None, result
    verification = field(result, "verification")
    assert verification is not None, result
    assert field(verification, "overall") == "pass", verification
    license_scan = field(result, "license_scan")
    assert license_scan is not None
    assert field(license_scan, "blocked") is not True, license_scan
    secret_scan = field(result, "secret_scan")
    assert secret_scan is not None
    assert field(secret_scan, "flagged") is not True, secret_scan

    # gen/<component>/ holds only what generation wrote and the manifest.
    assert gen_files_on_disk(repo_root) == {MODULE + ".py", ".provenance.json"}
    gen_dir = repo_root / "gen" / SLUG
    assert (gen_dir / (MODULE + ".py")).read_text(encoding="utf-8") == GENERATED_SOURCE
    manifest = json.loads((gen_dir / ".provenance.json").read_text(encoding="utf-8"))
    assert isinstance(manifest, dict)
    assert manifest["provenance_hit"] is False

    # The corpus still lints clean with the generated code in place.
    assert spec_linter.lint(None, repo_root).hard_failures == 0

    # Review packet.
    packet = review_packet_builder.build_review_packet([COMPONENT_ID, "R-CALC-001"], repo_root)
    assert COMPONENT_ID in field(packet, "regenerated_components"), packet
    flags = field(packet, "compliance_flags")
    assert field(flags, "license_scan") == [], flags
    assert field(flags, "secret_scan") == [], flags

    # Merge: the pipeline commits its output on its own branch and merges it.
    git(repo_root, "checkout", "-b", "pipeline")
    git(repo_root, "add", "-A")
    git(repo_root, "commit", "-m", "Generate " + COMPONENT_ID, name=PIPELINE_NAME, email=PIPELINE_EMAIL)
    git(repo_root, "checkout", "main")
    git(repo_root, "merge", "--no-ff", "-m", "Merge pipeline output for " + COMPONENT_ID,
        "pipeline", name=PIPELINE_NAME, email=PIPELINE_EMAIL)
    pipeline_merge = git(repo_root, "rev-parse", "HEAD").strip()

    parents = git(repo_root, "rev-list", "--parents", "-n", "1", pipeline_merge).split()
    assert len(parents) == 3, "the pipeline's merge is a real merge commit"

    authors = [
        line for line in git(
            repo_root, "log", "--format=%an\t%ae", spec_merge + ".." + pipeline_merge,
            "--", "gen/" + SLUG,
        ).splitlines() if line.strip()
    ]
    assert authors, "the pipeline committed gen/" + SLUG + "/"
    for line in authors:
        assert line == PIPELINE_NAME + "\t" + PIPELINE_EMAIL, (
            "a commit to gen/" + SLUG + "/ was authored by someone other than the pipeline: " + line
        )

    committed = set()
    for line in git(repo_root, "ls-tree", "-r", "--name-only", pipeline_merge, "gen/" + SLUG).splitlines():
        rel = line[len("gen/" + SLUG + "/"):]
        if "__pycache__" in rel.split("/"):
            continue
        committed.add(rel)
    assert committed == {MODULE + ".py", ".provenance.json"}