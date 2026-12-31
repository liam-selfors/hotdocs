# hotdocs-criterion: sha256:201311dd251cb0738dbe548ab253b9822816bd6aa4fc61ce9764013f7f5473e8
"""CS-ZERO-EDIT-001: a ratified spec change merged through the pipeline
yields a gen/<component>/ that passes every gate with zero human edits.

The fixture is a small non-sealed component, comp-adder, that realizes a
capability P-ADDER written under specs/product/. A stand-in model answers
both the generator, in its file-block reply format, and the test author,
in its single-file reply format. Each reply's markers are built from the
nonce read out of the prompt at run time.

The test then:

1. commits the spec change as a human ("spec merge");
2. runs lint and then `component_gate_runner.run_component_gates`
   (generation, verification and the scans);
3. records the pipeline's own merge commit.

It asserts that every gate passed. It also asserts that gen/adder/ holds
exactly the file generation wrote plus `.provenance.json`, ignoring
`__pycache__`. Finally, it asserts that no commit by anyone other than
the pipeline touched gen/adder/ between the spec merge and the
pipeline's merge commit.
"""

import hashlib
import importlib.util
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

import component_gate_runner


COMPONENT_ID = "comp-adder"
SLUG = "adder"
CAPABILITY_ID = "P-ADDER"
MODEL = "anthropic:claude-sonnet-5"

HUMAN_NAME = "Spec Author"
HUMAN_EMAIL = "spec-author@example.invalid"
PIPELINE_NAME = "hotdocs-pipeline"
PIPELINE_EMAIL = "pipeline@example.invalid"

ADDER_SRC = (
    "def add(a: int, b: int) -> int:\n"
    "    return a + b\n"
)

TEST_SRC = (
    "import adder\n"
    "\n"
    "\n"
    "def test_add_returns_sum():\n"
    "    assert adder.add(2, 3) == 5\n"
    "    assert adder.add(-4, 1) == -3\n"
    "    assert adder.add(0, 0) == 0\n"
    "    assert adder.add(10, 7) == 17\n"
)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def load_module(path, module_name):
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _build_corpus(repo_root):
    specs = repo_root / "specs"
    _write(
        specs / "glossary.md",
        "# Glossary\n"
        "\n"
        "- **Sum** — the result of adding two integers.\n",
    )
    _write(
        specs / "product" / (CAPABILITY_ID + ".md"),
        "---\n"
        "id: " + CAPABILITY_ID + "\n"
        "title: Adding Two Numbers\n"
        "status: ratified\n"
        "last_ratified_commit: 0000000\n"
        "owners: [pipeline-team]\n"
        "---\n"
        "\n"
        "# Adding Two Numbers\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A caller can add two integers.\n"
        "\n"
        "## Scope\n"
        "\n"
        "In scope: integer addition. Out of scope: everything else.\n"
        "\n"
        "## Capability scenario\n"
        "\n"
        "### CS-ADDER-001\n"
        "Covers: " + CAPABILITY_ID + "\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given two integers 2 and 3\n"
        "When they are added\n"
        "Then the result is 5\n"
        "```\n",
    )
    comp = specs / "components" / SLUG
    _write(
        comp / "component.md",
        "---\n"
        "id: " + COMPONENT_ID + "\n"
        "title: Adder\n"
        "status: ratified\n"
        "last_ratified_commit: 0000000\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "realizes: [" + CAPABILITY_ID + "]\n"
        "---\n"
        "\n"
        "# Adder\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Adds two integers and returns their sum.\n"
        "\n"
        "## Scope\n"
        "\n"
        "In scope: the `add` function. Out of scope: anything else.\n",
    )
    _write(
        comp / "constraints.md",
        "# Constraints\n"
        "\n"
        "Pure Python, standard library only.\n",
    )
    _write(
        comp / "requirements" / "R-ADDER-001.md",
        "# R-ADDER-001\n"
        "\n"
        "`add(a, b)` MUST return the sum of the integers `a` and `b`.\n",
    )
    _write(
        comp / "acceptance" / "AC-ADDER-001.md",
        "# AC-ADDER-001\n"
        "\n"
        "Covers: R-ADDER-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given the integers 2 and 3\n"
        "When add(2, 3) is called\n"
        "Then the result is 5\n"
        "```\n",
    )
    _write(
        comp / "interface" / "library.md",
        "# Library\n"
        "\n"
        "One module file, `adder.py`, never a package.\n"
        "\n"
        "```\n"
        "add(a: int, b: int) -> int\n"
        "```\n"
        "\n"
        "`add` returns `a + b`.\n",
    )


def _make_backend(log_path):
    gen_marker = re.compile(r"-----BEGIN FILE ([0-9a-f]+): ")
    test_marker = re.compile(r"-----BEGIN FILE ([0-9a-f]+)-----")

    def backend(prompt, model, **params):
        m = gen_marker.search(prompt)
        if m:
            nonce = m.group(1)
            with open(log_path, "a", encoding="utf-8") as fh:
                fh.write("generator\n")
            text = (
                "-----BEGIN FILE " + nonce + ": adder.py-----\n"
                + ADDER_SRC
                + "-----END FILE " + nonce + "-----\n"
                + "-----END REPLY " + nonce + "-----\n"
            )
            return {"text": text, "model": model, "backend": "stand-in",
                    "model_call_error": None}
        m = test_marker.search(prompt)
        if m:
            nonce = m.group(1)
            with open(log_path, "a", encoding="utf-8") as fh:
                fh.write("test_author\n")
            text = (
                "-----BEGIN FILE " + nonce + "-----\n"
                + TEST_SRC
                + "-----END FILE " + nonce + "-----\n"
            )
            return {"text": text, "model": model, "backend": "stand-in",
                    "model_call_error": None}
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("other\n")
        return {"text": None, "model": model, "backend": "stand-in",
                "model_call_error": {"category": "network",
                                     "message": "stand-in: unrecognized prompt"}}

    return backend


def _git(repo_root, *args, name=None, email=None):
    cmd = ["git", "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null"]
    if name is not None:
        cmd += ["-c", "user.name=" + name, "-c", "user.email=" + email]
    cmd += list(args)
    proc = subprocess.run(cmd, cwd=str(repo_root), capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    return proc.stdout


def _lint(repo_root):
    gen = next(p for p in Path(component_gate_runner.__file__).resolve().parents
               if p.name == "gen")
    base = gen / "spec-linter"
    path = (base / "spec_linter.py" if (base / "spec_linter.py").is_file()
            else base / "spec_linter" / "__init__.py")
    spec_linter = load_module(path, "spec_linter")
    return spec_linter.lint(None, repo_root)


def _files_under(directory):
    out = set()
    for p in directory.rglob("*"):
        rel = p.relative_to(directory)
        if "__pycache__" in rel.parts:
            continue
        if p.is_file():
            out.add(rel.as_posix())
    return out


def test_cs_zero_edit_001(tmp_path, monkeypatch):
    if shutil.which("git") is None:
        pytest.fail("git is required to record the spec merge and the pipeline merge")

    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    monkeypatch.chdir(repo_root)

    _build_corpus(repo_root)

    # The spec change, merged by a human.
    _git(repo_root, "init", "-q")
    _git(repo_root, "add", "-A")
    _git(repo_root, "commit", "-q", "-m", "Spec change: add comp-adder",
         name=HUMAN_NAME, email=HUMAN_EMAIL)
    spec_merge = _git(repo_root, "rev-parse", "HEAD").strip()

    # Lint first: the bundle must lint clean (R-LINT-006 included).
    report = _lint(repo_root)
    assert field(report, "hard_failures") == 0

    # Generation, verification and scans, all by the pipeline.
    log_path = tmp_path / "model-calls.log"
    backend = _make_backend(log_path)
    result = component_gate_runner.run_component_gates(
        COMPONENT_ID, repo_root, MODEL, 0, backend,
    )

    calls = log_path.read_text(encoding="utf-8").splitlines() if log_path.exists() else []
    assert "generator" in calls
    assert "test_author" in calls

    # Every gate passed.
    assert field(result, "blocked") is False, field(result, "block_reason")
    assert field(result, "block_reason") is None
    assert field(result, "model_call_error") is None
    verification = field(result, "verification")
    assert verification is not None
    assert field(verification, "overall") == "pass"
    license_scan = field(result, "license_scan")
    assert license_scan is not None
    assert field(license_scan, "blocked") is not True
    secret_scan = field(result, "secret_scan")
    assert secret_scan is not None
    assert field(secret_scan, "flagged") is not True

    # gen/adder/ holds only what generation wrote plus the manifest.
    gen_dir = repo_root / "gen" / SLUG
    assert _files_under(gen_dir) == {"adder.py", ".provenance.json"}
    assert (gen_dir / "adder.py").read_text(encoding="utf-8") == ADDER_SRC

    manifest = json.loads((gen_dir / ".provenance.json").read_text(encoding="utf-8"))
    code_files = manifest["code_files"]
    key = "gen/" + SLUG + "/adder.py"
    assert key in code_files
    digest = "sha256:" + hashlib.sha256((gen_dir / "adder.py").read_bytes()).hexdigest()
    assert code_files[key] == digest

    # The pipeline's own merge commit.
    _git(repo_root, "add", "-A")
    _git(repo_root, "commit", "-q", "-m", "Pipeline merge: comp-adder",
         name=PIPELINE_NAME, email=PIPELINE_EMAIL)

    authors = [
        line for line in _git(
            repo_root, "log", "--format=%an <%ae>",
            spec_merge + "..HEAD", "--", "gen/" + SLUG,
        ).splitlines() if line.strip()
    ]
    assert authors, "the pipeline's merge commit should touch gen/adder/"
    assert all(a == PIPELINE_NAME + " <" + PIPELINE_EMAIL + ">" for a in authors), authors

    tracked = {
        line[len("gen/" + SLUG + "/"):]
        for line in _git(repo_root, "ls-files", "gen/" + SLUG).splitlines()
        if line.strip() and "__pycache__" not in line.split("/")
    }
    assert tracked == {"adder.py", ".provenance.json"}