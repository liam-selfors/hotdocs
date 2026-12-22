# hotdocs-criterion: sha256:9acaba2e145147c875e98c0def6ca353ba4f0fecc3bc03dd6a094f6c8f63aadf
"""CS-ZERO-EDIT-001: a ratified, non-sealed component's spec change goes
through the pipeline and gen/<component>/ passes every gate with no human
commit to it between the spec merge and the pipeline's own merge commit,
holding only the files generation wrote and the provenance manifest."""

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

import component_gate_runner


HASH = "sha256:" + "0" * 64
GENERATED_FILES = {
    "foo.py": "def greet(name):\n    return \"hello \" + name\n",
}
PIPELINE_NAME = "hotdocs-pipeline"
PIPELINE_EMAIL = "pipeline@hotdocs.invalid"
HUMAN_NAME = "Human Developer"
HUMAN_EMAIL = "human@example.invalid"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def log_prelude(log_path):
    return (
        "import json\n"
        "import os\n"
        "from pathlib import Path\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "HASH = " + repr(HASH) + "\n"
        "\n"
        "def _log(line):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(line + '\\n')\n"
        "\n"
        "def _field(value, name):\n"
        "    if isinstance(value, dict):\n"
        "        return value.get(name)\n"
        "    return getattr(value, name, None)\n"
        "\n"
    )


PROVENANCE_CHECKER_BODY = '''
GATE_VERSIONS = {
    "compiler": "criterion-compiler@1.0.0",
    "generated_test": "generated_test@3.0.0",
    "verifier": "verifier-orchestrator@5.0.0",
    "license_scanner": "license_scanner@4.0.3+9f2c41ab07de",
    "secret_scanner": "secret_scanner@0.0.0",
    "generator": "generator@3.2.0+v12",
}


class ProvenanceKey:
    def __init__(self):
        self.spec_bundle_hash = HASH
        self.spec_bundle_parts = {"spec": HASH, "dependency_code": HASH}
        self.gate_versions = dict(GATE_VERSIONS)
        self.assets = [{"kind": "python", "path": ".", "definition_sha256": None,
                        "adapter_sha256": HASH, "versions": {"python": "3.14.6"},
                        "lockfile_sha256": None}]
        self.drivers = []


def current_sealed_key(component_id, repo_root):
    _log("current_sealed_key " + component_id)
    return None


def current_provenance_key(component_id, repo_root):
    _log("current_provenance_key " + component_id)
    return ProvenanceKey()


def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):
    _log("check_provenance " + component_id)
    return {
        "hit": False,
        "reason": "no manifest",
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
        "environment_changes": [],
        "environment_error": None,
    }


def check_sealed_provenance(component_id, repo_root):
    return {"hit": False, "sealed": False, "reason": "not_sealed",
            "verification_report": None, "license_scan": None, "secret_scan": None,
            "owners": None, "source_hash": None, "written_at": None}
'''

SPEC_REVIEWER_BODY = '''
def open_contradictions(component_id, repo_root):
    _log("open_contradictions " + component_id)
    return []
'''

SPEC_BUNDLE_ASSEMBLER_BODY = '''
class PreconditionFailure(Exception):
    pass


def assemble(component_id, repo_root, mode="cold"):
    _log("assemble " + component_id + " " + mode)
    return {
        "component_id": component_id,
        "spec_bundle_hash": HASH,
        "spec": "Foo spec",
        "interface": "greet(name: str) -> str",
        "constraints": "",
        "dependency_interfaces": {},
        "dependency_context": {},
        "dependency_usage": {},
        "vars": {},
        "glossary": "",
        "hint_code": None,
        "spec_bundle_parts": {"spec": HASH, "dependency_code": HASH},
    }


def assemble_criterion(component_id, criterion_id, repo_root):
    raise PreconditionFailure("not used")
'''

GENERATION_LOOP_BODY = '''
RETRIED_CATEGORIES = ("truncated_response", "missing_module", "empty_response",
                      "agent_budget_exhausted", "agent_unfinished", "undecodable_file",
                      "missing_asset", "malformed_layout")


class AttemptLoopResult:
    def __init__(self, passed, stop_reason, attempts, generation_result,
                 verification_report, surface_report):
        self.passed = passed
        self.stop_reason = stop_reason
        self.attempts = attempts
        self.generation_result = generation_result
        self.verification_report = verification_report
        self.surface_report = surface_report

    def to_dict(self):
        return {"passed": self.passed, "stop_reason": self.stop_reason,
                "attempts": self.attempts, "generation_result": self.generation_result,
                "verification_report": self.verification_report,
                "surface_report": self.surface_report}


def make_closures(model, seed, repo_root, llm_backend=None):
    def test_author(bundle):
        return {"model_call_error": {"category": "network", "message": "unused"}, "file": None}

    def judge(bundle):
        return {"result": "skipped", "rationale": None}

    return (test_author, judge)


def run_attempts(component_id, bundle, repo_root, model, *, mode="single", max_attempts=3,
                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,
                 on_attempt=None):
    _log("run_attempts " + component_id)
    slug = component_id[len("comp-"):] if component_id.startswith("comp-") else component_id
    out = Path(repo_root) / "gen" / slug
    out.mkdir(parents=True, exist_ok=True)
    for rel, content in FILES.items():
        target = out / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        with open(target, "w", encoding="utf-8", newline="") as fh:
            fh.write(content)
    generation_result = {
        "component_id": component_id,
        "spec_bundle_hash": _field(bundle, "spec_bundle_hash") if bundle is not None else HASH,
        "model": model,
        "prompt_version": "v12",
        "cache_hit": False,
        "files": dict(FILES),
        "model_call_error": None,
        "refused": None,
        "retry_feedback": retry_feedback,
        "mode": "single",
        "transcript_sha256": None,
        "turns": 1,
        "tool_calls": 0,
        "isolation": None,
    }
    verification_report = {
        "component_id": component_id,
        "criteria": [{"id": "AC-FOO-001", "covers": "R-FOO-001",
                      "kind": "generated-test", "result": "pass"}],
        "requirement_results": {"R-FOO-001": "pass"},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": 1.0,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 2,
        "mutation_killed": 2,
        "mutation_survivors": [],
        "assets": [{"kind": "python", "path": ".", "definition_sha256": None,
                    "adapter_sha256": HASH, "versions": {"python": "3.14.6"},
                    "lockfile_sha256": None}],
        "drivers": [],
        "overall": "pass",
    }
    surface_report = {"ok": True, "findings": []}
    attempt = {"number": 1, "outcome": "passed", "retry_feedback": [],
               "error_category": None, "surface_ok": True, "overall": "pass",
               "failed_requirements": [], "transcript_sha256": None,
               "reauthored_tests": []}
    if on_attempt is not None:
        on_attempt(attempt, generation_result, verification_report)
    return AttemptLoopResult(True, "passed", [attempt], generation_result,
                             verification_report, surface_report)
'''

PROVENANCE_TRACKER_BODY = '''
def write_attempt_record(component_id, generation_result, verification_report,
                         spec_bundle_hash, repo_root):
    _log("write_attempt_record " + component_id)
'''

LICENSE_SCANNER_BODY = '''
def gate_version(repo_root):
    return "license_scanner@4.0.3+9f2c41ab07de"


def scan(component_id, repo_root):
    _log("license_scan " + component_id)
    return {"component_id": component_id,
            "gate_version": "license_scanner@4.0.3+9f2c41ab07de",
            "similarity_score": 0.0, "blocked": False, "matches": []}
'''

SECRET_SCANNER_BODY = '''
def gate_version(repo_root):
    return "secret_scanner@0.0.0"


def scan(repo_root):
    _log("secret_scan")
    return {"scope": "repo", "gate_version": "secret_scanner@0.0.0",
            "flagged": False, "matches": []}
'''

PROVENANCE_WRITER_BODY = '''
class MissingInputError(Exception):
    pass


class InvalidSealedInputError(ValueError):
    pass


def write_provenance(component_id, inputs, repo_root):
    _log("write_provenance " + component_id)
    slug = component_id[len("comp-"):] if component_id.startswith("comp-") else component_id
    gr = _field(inputs, "generation_result")
    vr = _field(inputs, "verification_report")
    gate_versions = _field(inputs, "gate_versions") or {}
    attempts = _field(inputs, "attempts") or 0
    history = []
    for a in (_field(inputs, "attempt_history") or []):
        history.append({"number": a["number"], "outcome": a["outcome"],
                        "retry_feedback": a["retry_feedback"],
                        "error_category": a["error_category"],
                        "failed_requirements": a["failed_requirements"],
                        "transcript_sha256": a["transcript_sha256"]})
    manifest = {
        "spec_bundle_hash": _field(gr, "spec_bundle_hash"),
        "spec_bundle_parts": _field(inputs, "spec_bundle_parts"),
        "model_pin": _field(gr, "model"),
        "prompt_version": _field(gr, "prompt_version"),
        "retry_feedback": _field(gr, "retry_feedback"),
        "generation": {"mode": _field(gr, "mode") or "single",
                       "generator_version": gate_versions.get("generator"),
                       "transcript_sha256": _field(gr, "transcript_sha256"),
                       "turns": _field(gr, "turns"),
                       "tool_calls": _field(gr, "tool_calls"),
                       "isolation": _field(gr, "isolation")},
        "attempts": attempts,
        "attempt_history": history,
        "pipeline_version": "v1",
        "gate_versions": dict(gate_versions),
        "provenance_hit": bool(_field(inputs, "provenance_hit")),
        "generated_at": "2026-01-01T00:00:00Z",
        "verification_run_id": slug + "-attempt-" + str(attempts),
        "verification_report": vr,
        "license_scan": _field(inputs, "license_scan_result"),
        "secret_scan": _field(inputs, "secret_scan_result"),
        "assets": (vr or {}).get("assets", []) if isinstance(vr, dict) else [],
        "drivers": (vr or {}).get("drivers", []) if isinstance(vr, dict) else [],
    }
    text = json.dumps(manifest, indent=2) + "\\n"
    for base in ("gen", "verification"):
        target = Path(repo_root) / base / slug / ".provenance.json"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")


def write_sealed_provenance(component_id, inputs, repo_root):
    raise InvalidSealedInputError("not sealed")
'''


def build_fixture(repo_root, log_path):
    specs = repo_root / "specs" / "components" / "foo"
    write(specs / "component.md",
          "---\n"
          "id: comp-foo\n"
          "title: Foo\n"
          "status: ratified\n"
          "last_ratified_commit: 0000000\n"
          "owners: [pipeline-team]\n"
          "depends_on: []\n"
          "---\n"
          "\n"
          "# Foo\n"
          "\n"
          "## Purpose\n"
          "\n"
          "Greets a person by name.\n")
    write(specs / "requirements" / "R-FOO-001.md",
          "# R-FOO-001\n\n`greet(name)` MUST return `hello ` followed by `name`.\n")
    write(specs / "acceptance" / "AC-FOO-001.md",
          "# AC-FOO-001\n\n"
          "Covers: R-FOO-001\n"
          "Kind: generated-test\n\n"
          "```gherkin\n"
          "Given the name \"ada\"\n"
          "When greet is called with it\n"
          "Then the result is \"hello ada\"\n"
          "```\n")
    write(specs / "interface" / "library.md",
          "# Library\n\n```\ngreet(name: str) -> str\n```\n")
    write(specs / "constraints.md", "# Constraints\n\nNone.\n")

    prelude = log_prelude(log_path)
    fakes = {
        "provenance-checker": PROVENANCE_CHECKER_BODY,
        "spec-reviewer": SPEC_REVIEWER_BODY,
        "spec-bundle-assembler": SPEC_BUNDLE_ASSEMBLER_BODY,
        "generation-loop": "FILES = " + repr(GENERATED_FILES) + "\n" + GENERATION_LOOP_BODY,
        "provenance-tracker": PROVENANCE_TRACKER_BODY,
        "license-scanner": LICENSE_SCANNER_BODY,
        "secret-scanner": SECRET_SCANNER_BODY,
        "provenance-writer": PROVENANCE_WRITER_BODY,
    }
    for slug, body in fakes.items():
        module = slug.replace("-", "_")
        write(repo_root / "gen" / slug / (module + ".py"), prelude + body)

    write(repo_root / ".gitignore", "__pycache__/\n.hotdocs/\n")


def git(repo_root, *args, name=HUMAN_NAME, email=HUMAN_EMAIL):
    cmd = ["git", "-c", "user.name=" + name, "-c", "user.email=" + email,
           "-c", "commit.gpgsign=false", "-c", "core.autocrlf=false", *args]
    env = dict(os.environ)
    env["GIT_AUTHOR_NAME"] = name
    env["GIT_AUTHOR_EMAIL"] = email
    env["GIT_COMMITTER_NAME"] = name
    env["GIT_COMMITTER_EMAIL"] = email
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    done = subprocess.run(cmd, cwd=str(repo_root), env=env, capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    return done.stdout


def files_under(directory):
    found = set()
    for path in directory.rglob("*"):
        rel = path.relative_to(directory)
        if "__pycache__" in rel.parts:
            continue
        if path.is_file():
            found.add(rel.as_posix())
    return found


def test_cs_zero_edit_001_pipeline_merge_needs_no_human_edit(tmp_path):
    if shutil.which("git") is None:
        pytest.skip("git is required to observe commit authorship")

    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    build_fixture(repo_root, log_path)

    # The spec change lands (the "spec merge"), authored by a human.
    git(repo_root, "init", "-q")
    git(repo_root, "add", "-A")
    git(repo_root, "commit", "-q", "-m", "Spec: add comp-foo")
    spec_commit = git(repo_root, "rev-parse", "HEAD").strip()
    assert not (repo_root / "gen" / "foo").exists()

    def no_model(prompt, model, **params):
        return {"text": None, "model": model, "backend": "mock",
                "model_call_error": {"category": "network", "message": "no model in this test"}}

    # The pipeline runs: generation -> verification -> scans -> provenance.
    result = component_gate_runner.run_component_gates(
        "comp-foo", repo_root, "claude-sonnet-5", 0, no_model)

    calls = log_path.read_text(encoding="utf-8").splitlines()
    assert "run_attempts comp-foo" in calls
    assert "write_provenance comp-foo" in calls

    # Every gate passes.
    assert field(result, "blocked") is False
    assert field(result, "block_reason") is None
    assert field(result, "provenance_hit") is False
    assert field(field(result, "verification"), "overall") == "pass"
    assert field(field(result, "license_scan"), "blocked") is not True
    assert field(field(result, "secret_scan"), "flagged") is not True

    # gen/foo/ holds only the files generation wrote and the provenance manifest.
    gen_dir = repo_root / "gen" / "foo"
    assert files_under(gen_dir) == set(GENERATED_FILES) | {".provenance.json"}
    for rel, content in GENERATED_FILES.items():
        with open(gen_dir / rel, encoding="utf-8", newline="") as fh:
            assert fh.read() == content
    manifest = json.loads((gen_dir / ".provenance.json").read_text(encoding="utf-8"))
    assert isinstance(manifest, dict)

    # Nothing outside the pipeline's own outputs changed in the working tree.
    status = git(repo_root, "status", "--porcelain", "--untracked-files=all")
    changed = [line[3:] for line in status.splitlines() if line.strip()]
    assert changed, "the pipeline wrote nothing"
    for path in changed:
        assert path.startswith("gen/foo/") or path.startswith("verification/foo/"), path

    # The pipeline's own merge commit, with no human edit in between.
    git(repo_root, "add", "-A", name=PIPELINE_NAME, email=PIPELINE_EMAIL)
    git(repo_root, "commit", "-q", "-m", "Pipeline: merge comp-foo",
        name=PIPELINE_NAME, email=PIPELINE_EMAIL)

    authors = git(repo_root, "log", "--format=%an", spec_commit + "..HEAD",
                  "--", "gen/foo").splitlines()
    assert authors == [PIPELINE_NAME]
    human_authors = [a for a in authors if a != PIPELINE_NAME]
    assert human_authors == []

    tracked = set(git(repo_root, "ls-tree", "-r", "--name-only", "HEAD",
                      "--", "gen/foo").splitlines())
    tracked = {p[len("gen/foo/"):] for p in tracked}
    assert tracked == set(GENERATED_FILES) | {".provenance.json"}