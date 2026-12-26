# hotdocs-criterion: sha256:e229011a1e27f690af5193abe027fc6ce2320741e2f59961d3d135e26e2b47f0
import hashlib
import importlib.util
import os
import re
import subprocess
import sys
from pathlib import Path

import agentic_generator
import capability_scenario_verifier
import component_gate_runner
import review_packet_builder


MODEL = "anthropic:claude-sonnet-5"
SLUG = "doubler"
COMPONENT_ID = "comp-doubler"
CAPABILITY_ID = "P-DOUBLER"

HUMAN = ("Spec Author", "spec-author@example.invalid")
PIPELINE = ("hotdocs-pipeline", "pipeline@hotdocs.invalid")

GENERATOR_MARKER = re.compile(r"-----BEGIN FILE ([0-9a-f]{32}): ")
TEST_AUTHOR_MARKER = re.compile(r"-----BEGIN FILE ([0-9a-f]{32})-----")

CODE = "def double(n):\n" + "    return n * 2\n"

TEST_SOURCE = (
    "import doubler\n"
    "\n"
    "\n"
    "def test_double_returns_twice_its_argument():\n"
    "    assert doubler.double(3) == 6\n"
    "    assert doubler.double(0) == 0\n"
    "    assert doubler.double(-2) == -4\n"
    "    assert doubler.double(7) == 14\n"
    "    assert doubler.double(21) == 42\n"
)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def opt(value, name):
    if value is None:
        return None
    if isinstance(value, dict):
        return value.get(name)
    return getattr(value, name, None)


def load_spec_linter():
    gen = next(p for p in Path(agentic_generator.__file__).resolve().parents if p.name == "gen")
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    return spec_linter


def git(repo, author, *args):
    env = dict(os.environ)
    for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"):
        env.pop(key, None)
    env["GIT_AUTHOR_NAME"] = author[0]
    env["GIT_AUTHOR_EMAIL"] = author[1]
    env["GIT_COMMITTER_NAME"] = author[0]
    env["GIT_COMMITTER_EMAIL"] = author[1]
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["GIT_CONFIG_GLOBAL"] = os.devnull
    cmd = ["git", "-c", "commit.gpgsign=false", "-c", "core.hooksPath=" + os.devnull] + list(args)
    proc = subprocess.run(cmd, cwd=str(repo), env=env, capture_output=True, text=True)
    assert proc.returncode == 0, "git " + " ".join(args) + " failed: " + proc.stderr
    return proc.stdout


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def write_fixture(repo):
    specs = repo / "specs"
    write(
        specs / "glossary.md",
        "# Glossary\n"
        "\n"
        "Canonical vocabulary for this fixture corpus.\n"
        "\n"
        "- **Doubling** — multiplying an integer by two.\n",
    )
    comp = specs / "components" / SLUG
    write(
        comp / "component.md",
        "---\n"
        "id: comp-doubler\n"
        "title: Doubler\n"
        "status: ratified\n"
        "last_ratified_commit: 0000000\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "realizes: [P-DOUBLER]\n"
        "---\n"
        "\n"
        "# Doubler\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Doubles integers.\n",
    )
    write(
        comp / "constraints.md",
        "# Constraints\n"
        "\n"
        "Pure Python, standard library only; `double` has no side effects.\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n"
        "\n"
        "One module file, `doubler.py`, never a package.\n"
        "\n"
        "```\n"
        "double(n: int) -> int\n"
        "```\n"
        "\n"
        "`double` returns `n` multiplied by two.\n",
    )
    write(
        comp / "requirements" / "R-DOUBLER-001.md",
        "# R-DOUBLER-001\n"
        "\n"
        "`double(n)` MUST return `n * 2` for every integer `n`, negative and zero included.\n",
    )
    write(
        comp / "acceptance" / "AC-DOUBLER-001.md",
        "# AC-DOUBLER-001\n"
        "\n"
        "Covers: R-DOUBLER-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given the integers 3, 0, -2 and 7\n"
        "When double is called with each of them\n"
        "Then it returns 6, 0, -4 and 14 respectively\n"
        "```\n",
    )
    write(
        specs / "product" / "P-DOUBLER.md",
        "---\n"
        "id: P-DOUBLER\n"
        "title: Doubling\n"
        "status: ratified\n"
        "last_ratified_commit: 0000000\n"
        "owners: [pipeline-team]\n"
        "---\n"
        "\n"
        "# Doubling\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A caller can double any integer.\n"
        "\n"
        "## Scope\n"
        "\n"
        "In scope: integers.\n"
        "\n"
        "## Capability scenario\n"
        "\n"
        "### CS-DOUBLER-001\n"
        "Covers: P-DOUBLER\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given the integer 21\n"
        "When double is called with it\n"
        "Then it returns 42\n"
        "```\n",
    )


def make_backend(log_path):
    def backend(prompt, model, **params):
        match = GENERATOR_MARKER.search(prompt)
        if match:
            nonce = match.group(1)
            text = (
                "-----BEGIN FILE " + nonce + ": doubler.py-----\n"
                + CODE
                + "-----END FILE " + nonce + "-----\n"
                + "-----END REPLY " + nonce + "-----\n"
            )
            kind = "generator"
        else:
            match = TEST_AUTHOR_MARKER.search(prompt)
            if not match:
                with open(log_path, "a", encoding="utf-8") as fh:
                    fh.write("other\n")
                return {
                    "text": None,
                    "model": model,
                    "backend": "stand-in",
                    "model_call_error": {"category": "network", "message": "stand-in: unrecognised prompt"},
                }
            nonce = match.group(1)
            text = (
                "-----BEGIN FILE " + nonce + "-----\n"
                + TEST_SOURCE
                + "-----END FILE " + nonce + "-----\n"
            )
            kind = "test_author"
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write(kind + "\n")
        return {"text": text, "model": model, "backend": "stand-in", "model_call_error": None}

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


def test_cs_zero_edit_001_pipeline_merges_with_zero_human_edits(tmp_path, monkeypatch):
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)
    monkeypatch.delenv("HOTDOCS_PYTHON", raising=False)

    repo = tmp_path / "repo"
    repo.mkdir()
    monkeypatch.chdir(repo)
    log_path = tmp_path / "backend.log"
    backend = make_backend(log_path)

    # Base repository, then a human-authored spec change merged into main.
    write(repo / ".gitignore", "__pycache__/\n.hotdocs/\n")
    git(repo, HUMAN, "init", "-q")
    git(repo, HUMAN, "checkout", "-q", "-b", "main")
    git(repo, HUMAN, "add", "-A")
    git(repo, HUMAN, "commit", "-q", "-m", "initial")
    git(repo, HUMAN, "checkout", "-q", "-b", "spec/doubler")
    write_fixture(repo)
    git(repo, HUMAN, "add", "-A")
    git(repo, HUMAN, "commit", "-q", "-m", "spec: add comp-doubler")
    git(repo, HUMAN, "checkout", "-q", "main")
    git(repo, HUMAN, "merge", "-q", "--no-ff", "spec/doubler", "-m", "Merge spec change")
    spec_merge = git(repo, HUMAN, "rev-parse", "HEAD").strip()
    assert git(repo, HUMAN, "ls-tree", "-r", "--name-only", spec_merge, "--", "gen/" + SLUG).strip() == ""

    # Lint gate.
    spec_linter = load_spec_linter()
    assert spec_linter.lint(None, repo).hard_failures == 0

    # The pipeline works on its own branch from here on.
    git(repo, PIPELINE, "checkout", "-q", "-b", "pipeline/comp-doubler")

    # Generation and verification gates.
    result = component_gate_runner.run_component_gates(COMPONENT_ID, repo, MODEL, 0, backend)
    assert field(result, "blocked") is False, "blocked: " + repr(field(result, "block_reason"))
    assert field(result, "block_reason") is None
    assert field(result, "model_call_error") is None
    assert field(result, "provenance_hit") is False
    assert len(field(result, "attempts")) >= 1
    verification = field(result, "verification")
    assert field(verification, "overall") == "pass"
    assert opt(field(result, "license_scan"), "blocked") is not True
    assert opt(field(result, "secret_scan"), "flagged") is not True

    # Capability gate for the realized capability.
    cap = capability_scenario_verifier.run_capability_gates(CAPABILITY_ID, repo, MODEL, 0, backend)
    cap_report = field(cap, "capability_scenario_report")
    assert cap_report is not None
    assert field(field(cap_report, CAPABILITY_ID), "overall") == "pass"

    # Review packet.
    packet = review_packet_builder.build_review_packet([COMPONENT_ID], repo)
    assert COMPONENT_ID in field(packet, "regenerated_components")
    assert field(field(field(packet, "verification_results"), COMPONENT_ID), "overall") == "pass"
    flags = field(packet, "compliance_flags")
    assert list(field(flags, "license_scan")) == []
    assert list(field(flags, "secret_scan")) == []

    # The stand-in model answered both the generator and the test author.
    calls = log_path.read_text(encoding="utf-8").splitlines()
    assert "generator" in calls
    assert "test_author" in calls
    assert "other" not in calls

    # gen/<component>/ holds only what generation wrote plus the manifest.
    gen_dir = repo / "gen" / SLUG
    assert files_under(gen_dir) == {"doubler.py", ".provenance.json"}
    assert (gen_dir / "doubler.py").read_text(encoding="utf-8") == CODE

    import json

    manifest = json.loads((gen_dir / ".provenance.json").read_text(encoding="utf-8"))
    assert manifest["provenance_hit"] is False
    assert manifest["verification_report"]["overall"] == "pass"
    gen_code_files = {k: v for k, v in manifest["code_files"].items() if k.startswith("gen/" + SLUG + "/")}
    assert set(gen_code_files) == {"gen/" + SLUG + "/doubler.py"}
    digest = hashlib.sha256((gen_dir / "doubler.py").read_bytes()).hexdigest()
    assert gen_code_files["gen/" + SLUG + "/doubler.py"] == "sha256:" + digest

    # The pipeline's own commit and merge commit.
    git(repo, PIPELINE, "add", "-A")
    git(repo, PIPELINE, "commit", "-q", "-m", "pipeline: regenerate comp-doubler")
    git(repo, PIPELINE, "checkout", "-q", "main")
    git(repo, PIPELINE, "merge", "-q", "--no-ff", "pipeline/comp-doubler", "-m", "Merge pipeline output for comp-doubler")
    merge_commit = git(repo, PIPELINE, "rev-parse", "HEAD").strip()
    assert git(repo, PIPELINE, "log", "-1", "--format=%an", merge_commit).strip() == PIPELINE[0]

    # Zero human-authored commits touch gen/<component>/ between the spec merge and the pipeline merge.
    touching = git(
        repo, PIPELINE, "log", "--full-history", "--format=%H%x09%an%x09%ae",
        spec_merge + ".." + merge_commit, "--", "gen/" + SLUG,
    ).strip().splitlines()
    assert touching, "no commit brought gen/doubler/ in"
    for line in touching:
        _, name, email = line.split("\t")
        assert (name, email) == PIPELINE, "human commit touched gen/: " + line
    all_authors = git(repo, PIPELINE, "log", "--format=%an", spec_merge + ".." + merge_commit).strip().splitlines()
    assert all_authors and set(all_authors) == {PIPELINE[0]}

    committed = set(
        git(repo, PIPELINE, "ls-tree", "-r", "--name-only", merge_commit, "--", "gen/" + SLUG).strip().splitlines()
    )
    committed = {p for p in committed if "__pycache__" not in p.split("/")}
    assert committed == {"gen/" + SLUG + "/doubler.py", "gen/" + SLUG + "/.provenance.json"}
    assert git(repo, PIPELINE, "show", merge_commit + ":gen/" + SLUG + "/doubler.py") == CODE
    assert git(repo, PIPELINE, "status", "--porcelain", "--", "gen/" + SLUG).strip() == ""

    # Lint still passes on the merged state.
    assert spec_linter.lint(None, repo).hard_failures == 0