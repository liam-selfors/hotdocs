# hotdocs-criterion: sha256:0b138655769b75e9629befbf44ff0a69badf56b01698f30223a9a92277aca47d
"""CS-ZERO-EDIT-001: a spec change merged through the pipeline leaves
gen/<component>/ holding only what generation wrote plus the provenance
manifest, passing every gate, with no human-authored commit touching
gen/<component>/ between the spec merge and the pipeline's merge commit.
"""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

import component_gate_runner


SLUG = "widget"
COMPONENT_ID = "comp-widget"
MODEL = "claude-sonnet-5"
GENERATED_FILES = {"widget.py": "def make():\n    return 1\n"}

HUMAN_NAME = "Spec Author"
HUMAN_EMAIL = "spec-author@example.invalid"
PIPELINE_NAME = "hotdocs-pipeline"
PIPELINE_EMAIL = "pipeline@example.invalid"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


LOG_HELPER = (
    "def _log(line):\n"
    "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(line + '\\n')\n"
    "\n"
)


def header(log_path):
    return (
        "from pathlib import Path\n"
        "import hashlib\n"
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n" + LOG_HELPER
    )


PROVENANCE_CHECKER_SRC = '''
class _Key:
    def __init__(self):
        self.spec_bundle_hash = "sha256:" + "a" * 64
        self.spec_bundle_parts = {"spec": "sha256:" + "b" * 64,
                                  "dependency_code": "sha256:" + "c" * 64}
        self.gate_versions = {
            "compiler": "criterion-compiler@1.0.0",
            "generated_test": "generated_test@3.0.0",
            "verifier": "verifier-orchestrator@5.0.0",
            "license_scanner": "license_scanner@4.0.3",
            "secret_scanner": "secret_scanner@0.0.0",
            "generator": "generator@3.2.0+v12",
        }
        self.assets = [{"kind": "python", "path": ".", "definition_sha256": None,
                        "adapter_sha256": "sha256:" + "d" * 64,
                        "versions": {"python": "3.14.6"}, "lockfile_sha256": None}]
        self.drivers = []


def current_sealed_key(component_id, repo_root):
    _log("current_sealed_key")
    return None


def current_provenance_key(component_id, repo_root):
    _log("current_provenance_key")
    return _Key()


def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):
    _log("check_provenance")
    return {
        "hit": False,
        "reason": "no manifest",
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
    }


def check_sealed_provenance(component_id, repo_root):
    _log("check_sealed_provenance")
    return {"hit": False, "sealed": False, "reason": "not_sealed",
            "verification_report": None, "license_scan": None, "secret_scan": None,
            "owners": None, "source_hash": None, "written_at": None}
'''

ASSEMBLER_SRC = '''
class PreconditionFailure(Exception):
    pass


def assemble(component_id, repo_root, mode="cold"):
    _log("assemble")
    return {
        "component_id": component_id,
        "spec_bundle_hash": "sha256:" + "a" * 64,
        "spec": "spec",
        "interface": "make() -> int",
        "constraints": "",
        "dependency_interfaces": {},
        "dependency_context": {},
        "dependency_usage": {},
        "vars": {},
        "glossary": "",
        "hint_code": None,
        "spec_bundle_parts": {"spec": "sha256:" + "b" * 64,
                              "dependency_code": "sha256:" + "c" * 64},
    }


def assemble_criterion(component_id, criterion_id, repo_root):
    _log("assemble_criterion")
    return {
        "component_id": component_id,
        "criterion_id": criterion_id,
        "covers": "R-WIDGET-001",
        "criterion_text": "",
        "requirement_text": "",
        "interface": "",
        "glossary": "",
        "dependency_interfaces": {},
        "testing": "",
        "fixtures": {},
    }
'''

SPEC_REVIEWER_SRC = '''
def open_contradictions(component_id, repo_root):
    _log("open_contradictions")
    return []
'''

GENERATOR_SRC_TAIL = '''
GATE_VERSION = "generator@3.2.0"
PROMPT_VERSION = "v12"


def _slug(component_id):
    return component_id[len("comp-"):] if component_id.startswith("comp-") else component_id


def write_files(component_id, files, repo_root=None):
    target = Path(repo_root) / "gen" / _slug(component_id)
    target.mkdir(parents=True, exist_ok=True)
    for rel, content in files.items():
        p = target / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")


def check_write_allowed(bundle, repo_root=None):
    return None


def render_prompt_sections(bundle, retry_feedback=None):
    return [("Spec", bundle["spec"])]


def check_assets(component_id, files, repo_root=None):
    return (None, [])


def check_asset_environment(component_id, repo_root=None):
    return (None, [])


def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):
    _log("generate")
    files = dict(FILES)
    if bundle["hint_code"] is None:
        write_files(bundle["component_id"], files, repo_root)
    return {
        "component_id": bundle["component_id"],
        "spec_bundle_hash": bundle["spec_bundle_hash"],
        "model": model,
        "prompt_version": PROMPT_VERSION,
        "cache_hit": False,
        "files": files,
        "model_call_error": None,
        "refused": None,
        "retry_feedback": list(retry_feedback) if retry_feedback else None,
        "mode": "single",
        "transcript_sha256": None,
        "turns": 1,
        "tool_calls": 0,
        "isolation": None,
    }


def commit_cache(result, repo_root=None):
    _log("commit_cache")
'''

SURFACE_CHECKER_SRC = '''
GATE_VERSION = "surface-checker@1.2.0"


def check_surface(component_id, repo_root, code_dir=None):
    _log("check_surface")
    return {"ok": True, "findings": []}
'''

VERIFIER_SRC = '''
GATE_VERSION = "verifier-orchestrator@5.0.0"
DEFAULT_TEST_TIMEOUT = 300.0


def verify(component_id, repo_root, judge=None, test_author=None):
    _log("verify")
    return {
        "component_id": component_id,
        "criteria": [{"id": "AC-WIDGET-001", "covers": "R-WIDGET-001",
                      "kind": "generated-test", "result": "pass"}],
        "requirement_results": {"R-WIDGET-001": "pass"},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": 1.0,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 1,
        "mutation_killed": 1,
        "mutation_survivors": [],
        "assets": [{"kind": "python", "path": ".", "definition_sha256": None,
                    "adapter_sha256": "sha256:" + "d" * 64,
                    "versions": {"python": "3.14.6"}, "lockfile_sha256": None}],
        "drivers": [],
        "overall": "pass",
    }
'''

LICENSE_SCANNER_SRC = '''
def gate_version(repo_root):
    return "license_scanner@4.0.3"


def scan(component_id, repo_root):
    _log("license_scan")
    return {"component_id": component_id, "gate_version": "license_scanner@4.0.3",
            "similarity_score": 0.0, "blocked": False, "matches": []}
'''

SECRET_SCANNER_SRC = '''
def gate_version(repo_root):
    return "secret_scanner@0.0.0"


def scan(repo_root):
    _log("secret_scan")
    return {"scope": "repo", "gate_version": "secret_scanner@0.0.0",
            "flagged": False, "matches": []}
'''

PROVENANCE_TRACKER_SRC = '''
def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):
    _log("write_attempt_record")
'''

PROVENANCE_WRITER_SRC = '''
class MissingInputError(Exception):
    pass


class InvalidSealedInputError(ValueError):
    pass


def _get(value, name):
    if isinstance(value, dict):
        return value.get(name)
    return getattr(value, name, None)


def _slug(component_id):
    return component_id[len("comp-"):] if component_id.startswith("comp-") else component_id


def code_files(component_id, repo_root):
    root = Path(repo_root)
    slug = _slug(component_id)
    out = {}
    for base in (root / "gen" / slug, root / "verification" / slug / "generated-test"):
        if not base.is_dir():
            continue
        for p in sorted(base.rglob("*")):
            if not p.is_file() or "__pycache__" in p.parts or p.name == ".provenance.json":
                continue
            rel = p.relative_to(root).as_posix()
            out[rel] = "sha256:" + hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def write_provenance(component_id, inputs, repo_root):
    _log("write_provenance")
    gen_result = inputs["generation_result"]
    report = inputs["verification_report"]
    if _get(gen_result, "files") and report is None:
        raise MissingInputError("verification_report")
    if hasattr(report, "to_dict"):
        report = report.to_dict()
    slug = _slug(component_id)
    attempts = inputs["attempts"]
    manifest = {
        "spec_bundle_hash": _get(gen_result, "spec_bundle_hash"),
        "spec_bundle_parts": inputs.get("spec_bundle_parts"),
        "model_pin": _get(gen_result, "model"),
        "prompt_version": _get(gen_result, "prompt_version"),
        "retry_feedback": _get(gen_result, "retry_feedback"),
        "generation": {"mode": _get(gen_result, "mode") or "single",
                       "generator_version": "generator@3.2.0+v12",
                       "transcript_sha256": _get(gen_result, "transcript_sha256"),
                       "turns": _get(gen_result, "turns"),
                       "tool_calls": _get(gen_result, "tool_calls"),
                       "isolation": _get(gen_result, "isolation")},
        "attempts": attempts,
        "attempt_history": [],
        "pipeline_version": "v1",
        "gate_versions": dict(inputs["gate_versions"]),
        "provenance_hit": bool(inputs["provenance_hit"]),
        "generated_at": "2026-01-01T00:00:00Z",
        "verification_run_id": slug + "-attempt-" + str(attempts),
        "verification_report": report,
        "license_scan": inputs["license_scan_result"],
        "secret_scan": inputs["secret_scan_result"],
        "assets": [],
        "drivers": [],
        "code_files": code_files(component_id, repo_root),
    }
    text = json.dumps(manifest, indent=2, sort_keys=False, default=str) + "\\n"
    for d in (Path(repo_root) / "gen" / slug, Path(repo_root) / "verification" / slug):
        d.mkdir(parents=True, exist_ok=True)
        (d / ".provenance.json").write_text(text, encoding="utf-8")


def write_sealed_provenance(component_id, inputs, repo_root):
    raise InvalidSealedInputError("not sealed")
'''


def build_fixture(repo_root, log_path):
    comp = repo_root / "specs" / "components" / SLUG
    write(
        comp / "component.md",
        "---\n"
        "id: " + COMPONENT_ID + "\n"
        "title: Widget\n"
        "status: ratified\n"
        "last_ratified_commit: 0000000\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Widget\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Makes widgets.\n",
    )
    write(
        comp / "requirements" / "R-WIDGET-001.md",
        "# R-WIDGET-001\n\n`make()` MUST return `1`.\n",
    )
    write(
        comp / "acceptance" / "AC-WIDGET-001.md",
        "# AC-WIDGET-001\n"
        "\n"
        "Covers: R-WIDGET-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given the widget module\n"
        "When make is called\n"
        "Then it returns 1\n"
        "```\n",
    )
    write(comp / "interface" / "library.md", "# Library\n\n```\nmake() -> int\n```\n")
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(repo_root / "specs" / "glossary.md", "# Glossary\n")
    write(repo_root / ".gitignore", "__pycache__/\n")

    head = header(log_path)
    fakes = {
        ("provenance-checker", "provenance_checker"): head + PROVENANCE_CHECKER_SRC,
        ("spec-bundle-assembler", "spec_bundle_assembler"): head + ASSEMBLER_SRC,
        ("spec-reviewer", "spec_reviewer"): head + SPEC_REVIEWER_SRC,
        ("generator", "generator"): head + "FILES = " + repr(GENERATED_FILES) + "\n" + GENERATOR_SRC_TAIL,
        ("surface-checker", "surface_checker"): head + SURFACE_CHECKER_SRC,
        ("verifier-orchestrator", "verifier_orchestrator"): head + VERIFIER_SRC,
        ("license-scanner", "license_scanner"): head + LICENSE_SCANNER_SRC,
        ("secret-scanner", "secret_scanner"): head + SECRET_SCANNER_SRC,
        ("provenance-tracker", "provenance_tracker"): head + PROVENANCE_TRACKER_SRC,
        ("provenance-writer", "provenance_writer"): head + PROVENANCE_WRITER_SRC,
    }
    for (dep_slug, module_name), src in fakes.items():
        write(repo_root / "gen" / dep_slug / (module_name + ".py"), src)


def git(repo_root, *args, name=None, email=None):
    env = dict(os.environ)
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["GIT_CONFIG_GLOBAL"] = os.devnull
    if name is not None:
        env["GIT_AUTHOR_NAME"] = name
        env["GIT_AUTHOR_EMAIL"] = email
        env["GIT_COMMITTER_NAME"] = name
        env["GIT_COMMITTER_EMAIL"] = email
    proc = subprocess.run(
        ["git", "-c", "commit.gpgsign=false", "-c", "init.defaultBranch=main", *args],
        cwd=str(repo_root), env=env, capture_output=True, text=True,
    )
    assert proc.returncode == 0, proc.stderr
    return proc.stdout


def list_gen_files(repo_root):
    base = repo_root / "gen" / SLUG
    out = set()
    for p in base.rglob("*"):
        rel = p.relative_to(base)
        if "__pycache__" in rel.parts or not p.is_file():
            continue
        out.add(rel.as_posix())
    return out


def test_cs_zero_edit_001_pipeline_merge_needs_no_human_edit(tmp_path):
    if shutil.which("git") is None:
        pytest.skip("git is not available")

    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    build_fixture(repo_root, log_path)

    # The spec change is merged by a human.
    git(repo_root, "init", "-q")
    git(repo_root, "add", "-A")
    git(repo_root, "commit", "-q", "-m", "spec change", name=HUMAN_NAME, email=HUMAN_EMAIL)
    spec_commit = git(repo_root, "rev-parse", "HEAD").strip()
    assert not (repo_root / "gen" / SLUG).exists()

    # The pipeline runs, untouched by any human.
    result = component_gate_runner.run_component_gates(COMPONENT_ID, repo_root, MODEL)

    calls = log_path.read_text(encoding="utf-8").splitlines()
    assert "generate" in calls
    assert "verify" in calls
    assert "write_provenance" in calls

    # Every gate passed.
    assert field(result, "component_id") == COMPONENT_ID
    assert field(result, "blocked") is False
    assert field(result, "block_reason") is None
    assert field(result, "model_call_error") is None
    assert field(result, "contradictions") == []
    assert field(field(result, "verification"), "overall") == "pass"
    assert field(field(result, "license_scan"), "blocked") is not True
    assert field(field(result, "secret_scan"), "flagged") is not True

    # gen/<component>/ holds only what generation wrote plus the manifest.
    assert list_gen_files(repo_root) == set(GENERATED_FILES) | {".provenance.json"}
    for rel, content in GENERATED_FILES.items():
        assert (repo_root / "gen" / SLUG / rel).read_text(encoding="utf-8") == content

    # The pipeline's own merge commit.
    git(repo_root, "add", "-A")
    git(repo_root, "commit", "-q", "-m", "pipeline merge", name=PIPELINE_NAME, email=PIPELINE_EMAIL)

    authors = git(
        repo_root, "log", "--format=%an <%ae>", spec_commit + "..HEAD", "--", "gen/" + SLUG,
    ).splitlines()
    assert authors, "the pipeline's merge commit must touch gen/" + SLUG
    assert set(authors) == {PIPELINE_NAME + " <" + PIPELINE_EMAIL + ">"}

    tracked = set(
        line[len("gen/" + SLUG + "/"):]
        for line in git(repo_root, "ls-files", "gen/" + SLUG).splitlines()
    )
    tracked = {t for t in tracked if "__pycache__" not in t.split("/")}
    assert tracked == set(GENERATED_FILES) | {".provenance.json"}