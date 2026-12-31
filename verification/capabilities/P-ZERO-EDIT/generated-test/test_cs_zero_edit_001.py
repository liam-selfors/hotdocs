# hotdocs-criterion: sha256:fd3670649be7df30247f5eb5da431404852d12c7a3b9cb32a7e94e18601d1075
"""CS-ZERO-EDIT-001: a ratified spec change merged through the pipeline
(lint -> generation -> verification -> review packet -> merge) yields a
gen/<component>/ that passes every gate with no human commit to it, holding
only the files generation wrote plus the provenance manifest."""

import importlib.util
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import agentic_generator
import capability_scenario_verifier
import component_gate_runner
import review_packet_builder


COMPONENT_ID = "comp-zero-widget"
SLUG = "zero-widget"
MODULE = "zero_widget"
CAPABILITY_ID = "P-ZERO-WIDGET"
MODEL = "anthropic:claude-sonnet-5-6"

HUMAN_NAME = "Spec Author"
HUMAN_EMAIL = "spec-author@example.invalid"
BOT_NAME = "hotdocs-pipeline"
BOT_EMAIL = "pipeline@example.invalid"

GENERATED_PATH = MODULE + ".py"

GENERATED_CODE = (
    '"""Even-number check."""\n'
    "\n"
    "\n"
    "def is_even(n: int) -> bool:\n"
    '    """Return True exactly when n is divisible by two."""\n'
    "    return n % 2 == 0\n"
)

AUTHORED_TEST = (
    "import " + MODULE + "\n"
    "\n"
    "\n"
    "def test_is_even_values():\n"
    "    assert " + MODULE + ".is_even(0) is True\n"
    "    assert " + MODULE + ".is_even(2) is True\n"
    "    assert " + MODULE + ".is_even(10) is True\n"
    "    assert " + MODULE + ".is_even(-4) is True\n"
    "    assert " + MODULE + ".is_even(7) is False\n"
    "    assert " + MODULE + ".is_even(11) is False\n"
    "    assert " + MODULE + ".is_even(-3) is False\n"
)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def opt(value, name):
    if value is None:
        return None
    if isinstance(value, dict):
        return value.get(name)
    return getattr(value, name, None)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_fixture(repo_root):
    comp = repo_root / "specs" / "components" / SLUG
    write(
        comp / "component.md",
        "---\n"
        "id: " + COMPONENT_ID + "\n"
        "title: Zero Widget\n"
        "status: ratified\n"
        "last_ratified_commit: 0000000\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "realizes: [" + CAPABILITY_ID + "]\n"
        "---\n"
        "\n"
        "# Zero Widget\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Tells whether an integer is even.\n",
    )
    write(
        comp / "requirements" / "R-ZW-001.md",
        "# R-ZW-001\n"
        "\n"
        "`is_even(n)` MUST return `True` exactly when the integer `n` is\n"
        "divisible by two, zero and negative integers included, and `False`\n"
        "otherwise.\n",
    )
    write(
        comp / "acceptance" / "AC-ZW-001.md",
        "# AC-ZW-001\n"
        "\n"
        "Covers: R-ZW-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given the integers 0, 2, -4, 7 and -3\n"
        "When is_even is called with each of them\n"
        "Then it returns True for 0, 2 and -4 and False for 7 and -3\n"
        "```\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n"
        "\n"
        "One module file, `" + MODULE + ".py`, never a package.\n"
        "\n"
        "```\n"
        "is_even(n: int) -> bool\n"
        "```\n"
        "\n"
        "`is_even` returns `True` exactly when `n` is divisible by two.\n",
    )
    write(
        comp / "constraints.md",
        "# Constraints\n"
        "\n"
        "Standard library only; no I/O, no network access.\n",
    )
    write(
        repo_root / "specs" / "glossary.md",
        "# Glossary\n"
        "\n"
        "- **Even** - an integer divisible by two with no remainder.\n",
    )
    write(
        repo_root / "specs" / "product" / "zero-widget.md",
        "---\n"
        "id: " + CAPABILITY_ID + "\n"
        "title: Even Check\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "---\n"
        "\n"
        "# Even Check\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A caller can ask whether an integer is even.\n"
        "\n"
        "## Scope\n"
        "\n"
        "In scope: integers. Out of scope: every other type.\n"
        "\n"
        "## Capability scenario\n"
        "\n"
        "### CS-ZERO-WIDGET-001\n"
        "Covers: " + CAPABILITY_ID + "\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given the zero-widget module\n"
        "When is_even is called with 10 and with 11\n"
        "Then it returns True for 10 and False for 11\n"
        "```\n",
    )


def git_env(name, email):
    env = dict(os.environ)
    env["GIT_AUTHOR_NAME"] = name
    env["GIT_AUTHOR_EMAIL"] = email
    env["GIT_COMMITTER_NAME"] = name
    env["GIT_COMMITTER_EMAIL"] = email
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    return env


def git(repo_root, args, name=HUMAN_NAME, email=HUMAN_EMAIL):
    cmd = ["git", "-c", "commit.gpgsign=false", "-c", "core.hooksPath=" + os.devnull]
    cmd += list(args)
    proc = subprocess.run(
        cmd, cwd=str(repo_root), env=git_env(name, email),
        capture_output=True, text=True,
    )
    assert proc.returncode == 0, "git " + " ".join(args) + " failed: " + proc.stderr
    return proc.stdout


def load_spec_linter():
    gen = next(p for p in Path(agentic_generator.__file__).resolve().parents if p.name == "gen")
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    return spec_linter


def make_backend(log_path):
    generator_marker = re.compile(r"-----BEGIN FILE ([0-9a-f]+): ")
    author_marker = re.compile(r"-----BEGIN FILE ([0-9a-f]+)-----")

    def log(line):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write(line + "\n")

    def backend(prompt, model, **params):
        m = generator_marker.search(prompt)
        if m is not None:
            nonce = m.group(1)
            log("generator\t" + GENERATED_PATH)
            text = (
                "-----BEGIN FILE " + nonce + ": " + GENERATED_PATH + "-----\n"
                + GENERATED_CODE
                + "-----END FILE " + nonce + "-----\n"
                + "-----END REPLY " + nonce + "-----\n"
            )
        else:
            m = author_marker.search(prompt)
            if m is not None:
                nonce = m.group(1)
                log("test_author")
                text = (
                    "-----BEGIN FILE " + nonce + "-----\n"
                    + AUTHORED_TEST
                    + "-----END FILE " + nonce + "-----\n"
                )
            else:
                log("other")
                text = "pass"
        return {"text": text, "model": model, "backend": "stand-in", "model_call_error": None}

    return backend


def gen_files(repo_root):
    gen_dir = repo_root / "gen" / SLUG
    found = set()
    for p in gen_dir.rglob("*"):
        rel = p.relative_to(gen_dir)
        if "__pycache__" in rel.parts:
            continue
        if p.is_file():
            found.add(rel.as_posix())
    return found


def test_cs_zero_edit_001(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "stand-in-model.log"
    log_path.write_text("", encoding="utf-8")
    monkeypatch.chdir(repo_root)

    # A repository whose main branch receives the spec change by a human merge.
    git(repo_root, ["init", "-q"])
    git(repo_root, ["symbolic-ref", "HEAD", "refs/heads/main"])
    write(repo_root / "README.md", "# Fixture project\n")
    write(repo_root / ".gitignore", "__pycache__/\n.hotdocs/\n")
    git(repo_root, ["add", "-A"])
    git(repo_root, ["commit", "-q", "-m", "base"])

    git(repo_root, ["checkout", "-q", "-b", "spec/zero-widget"])
    build_fixture(repo_root)
    git(repo_root, ["add", "-A"])
    git(repo_root, ["commit", "-q", "-m", "spec: add zero-widget"])
    git(repo_root, ["checkout", "-q", "main"])
    git(repo_root, ["merge", "-q", "--no-ff", "-m", "Merge spec change", "spec/zero-widget"])
    spec_merge = git(repo_root, ["rev-parse", "HEAD"]).strip()

    # Lint.
    spec_linter = load_spec_linter()
    assert spec_linter.lint(None, repo_root).hard_failures == 0

    # The pipeline works on its own branch.
    git(repo_root, ["checkout", "-q", "-b", "pipeline/zero-widget"], BOT_NAME, BOT_EMAIL)
    backend = make_backend(log_path)

    # Generation and verification.
    result = component_gate_runner.run_component_gates(
        COMPONENT_ID, repo_root, MODEL, 0, llm_backend=backend,
    )
    assert field(result, "blocked") is False, json.dumps(
        {"block_reason": field(result, "block_reason"),
         "attempts": field(result, "attempts")}, default=str)
    verification = field(result, "verification")
    assert verification is not None
    assert field(verification, "overall") == "pass"
    assert opt(field(result, "license_scan"), "blocked") is not True
    assert opt(field(result, "secret_scan"), "flagged") is not True

    log_lines = log_path.read_text(encoding="utf-8").splitlines()
    generated = {line.split("\t", 1)[1] for line in log_lines if line.startswith("generator\t")}
    assert generated == {GENERATED_PATH}

    # The capability this component realizes passes its scenario gate.
    cap = capability_scenario_verifier.run_capability_gates(
        CAPABILITY_ID, repo_root, MODEL, 0, backend,
    )
    cap_report = field(cap, "capability_scenario_report")
    assert cap_report is not None
    assert field(field(cap_report, CAPABILITY_ID), "overall") == "pass"

    # Review packet.
    packet = review_packet_builder.build_review_packet(
        [COMPONENT_ID, "R-ZW-001", "AC-ZW-001", CAPABILITY_ID], repo_root,
    )
    flags = field(packet, "compliance_flags")
    assert list(field(flags, "license_scan")) == []
    assert list(field(flags, "secret_scan")) == []
    assert COMPONENT_ID in list(field(packet, "regenerated_components"))
    packet_verification = field(field(packet, "verification_results"), COMPONENT_ID)
    assert field(packet_verification, "overall") == "pass"

    # gen/<component>/ holds only what generation wrote plus the manifest.
    expected = generated | {".provenance.json"}
    assert gen_files(repo_root) == expected
    assert (repo_root / "gen" / SLUG / GENERATED_PATH).read_text(encoding="utf-8") == GENERATED_CODE
    manifest = json.loads((repo_root / "gen" / SLUG / ".provenance.json").read_text(encoding="utf-8"))
    prefix = "gen/" + SLUG + "/"
    recorded = {k[len(prefix):] for k in manifest["code_files"] if k.startswith(prefix)}
    assert recorded == generated

    # The pipeline's own commit and merge.
    git(repo_root, ["add", "-A"], BOT_NAME, BOT_EMAIL)
    git(repo_root, ["commit", "-q", "-m", "pipeline: generate zero-widget"], BOT_NAME, BOT_EMAIL)
    git(repo_root, ["checkout", "-q", "main"], BOT_NAME, BOT_EMAIL)
    git(repo_root, ["merge", "-q", "--no-ff", "-m", "Merge pipeline output", "pipeline/zero-widget"],
        BOT_NAME, BOT_EMAIL)
    pipeline_merge = git(repo_root, ["rev-parse", "HEAD"]).strip()

    parents = git(repo_root, ["rev-list", "--parents", "-n", "1", pipeline_merge]).split()
    assert len(parents) == 3, "the pipeline's final commit is a merge commit"
    merge_author = git(repo_root, ["log", "-1", "--format=%an\t%ae", pipeline_merge]).strip()
    assert merge_author == BOT_NAME + "\t" + BOT_EMAIL

    touching = [
        line for line in git(
            repo_root,
            ["log", "--full-history", "--format=%H\t%an\t%ae",
             spec_merge + ".." + pipeline_merge, "--", "gen/" + SLUG],
        ).splitlines() if line.strip()
    ]
    assert touching, "the pipeline's commits are the ones that wrote gen/" + SLUG + "/"
    for line in touching:
        _sha, name, email = line.split("\t")
        assert (name, email) == (BOT_NAME, BOT_EMAIL), "human commit to gen/: " + line

    # After the merge, gen/<component>/ still holds exactly the same files.
    assert gen_files(repo_root) == expected
    assert (repo_root / "gen" / SLUG / GENERATED_PATH).read_text(encoding="utf-8") == GENERATED_CODE