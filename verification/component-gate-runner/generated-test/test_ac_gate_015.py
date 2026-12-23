# hotdocs-criterion: sha256:97462af468b0847aa7fab5d909bd51b8e2eb993bf464c05ad9f6c9b9296be4f3
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


CONTRA = [{"criterion_id": "AC-FOO-001", "missing": "two vs three"}]

GATE_VERSIONS = {
    "compiler": "criterion-compiler@1.0.0",
    "generated_test": "generated_test@1.0.0",
    "verifier": "verifier-orchestrator@5.0.0",
    "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
    "secret_scanner": "secret_scanner@0.0.0",
    "generator": "generator@3.0.0+v11",
}

ASSETS = [{"kind": "python", "path": ".", "definition_sha256": None,
           "adapter_sha256": "sha256:aa", "versions": {"python": "3.12.4"},
           "lockfile_sha256": None}]

MISS = {
    "hit": False,
    "reason": "no manifest",
    "verification_report": None,
    "license_scan": None,
    "secret_scan": None,
    "environment_changes": [],
    "environment_error": None,
    "code_changes": [],
}

VR = {
    "component_id": "comp-foo",
    "criteria": [{"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "generated-test", "result": "pass"}],
    "requirement_results": {"R-FOO-001": "pass"},
    "interface_drift": False,
    "interface_drift_findings": [],
    "mutation_score": 0.92,
    "mutation_error": None,
    "mutation_threshold": 0.8,
    "mutation_mutants": 25,
    "mutation_killed": 23,
    "mutation_survivors": [],
    "assets": ASSETS,
    "drivers": [],
    "overall": "pass",
}

GEN = {
    "component_id": "comp-foo",
    "spec_bundle_hash": "sha256:ab",
    "model": "m",
    "prompt_version": "v12",
    "cache_hit": False,
    "files": {"foo.py": "X = 1\n"},
    "model_call_error": None,
    "refused": None,
    "retry_feedback": None,
    "mode": "single",
    "transcript_sha256": None,
    "turns": 1,
    "tool_calls": 0,
    "isolation": None,
}

LOOP = {
    "passed": True,
    "stop_reason": "passed",
    "attempts": [{"number": 1, "outcome": "passed", "retry_feedback": [],
                  "error_category": None, "surface_ok": True, "overall": "pass",
                  "failed_requirements": [], "transcript_sha256": None,
                  "reauthored_tests": []}],
    "generation_result": GEN,
    "verification_report": VR,
    "surface_report": {"ok": True, "findings": []},
}

LICENSE = {
    "component_id": "comp-foo",
    "gate_version": "license_scanner@4.0.0-no-reference-corpus",
    "evaluated": False,
    "reason": "no-reference-corpus",
    "similarity_score": None,
    "block_threshold": None,
    "blocked": False,
    "matches": [],
    "notified": False,
    "notification_delivery_error": None,
    "cache_hit": False,
}

SECRET = {
    "scope": "full",
    "gate_version": "secret_scanner@0.0.0",
    "flagged": False,
    "matches": [],
    "allowed": [],
    "digests": [],
    "unused_allowlist_entries": [],
    "notified": False,
    "notification_delivery_error": None,
    "cache_hit": False,
}

SPEC_BUNDLE = {
    "component_id": "comp-foo",
    "spec_bundle_hash": "sha256:ab",
    "spec": "spec",
    "interface": "iface",
    "constraints": "",
    "dependency_interfaces": {},
    "dependency_context": {},
    "dependency_usage": {},
    "vars": {},
    "glossary": "",
    "hint_code": None,
    "spec_bundle_parts": {"spec": "sha256:01", "dependency_code": "sha256:02"},
}

CRIT_BUNDLE = {
    "component_id": "comp-foo",
    "criterion_id": "AC-FOO-001",
    "covers": "R-FOO-001",
    "criterion_text": "t",
    "requirement_text": "r",
    "interface": "i",
    "glossary": "",
    "dependency_interfaces": {},
    "testing": "",
}

REVIEW = {
    "targets": [],
    "criteria_checked": [],
    "findings": [],
    "gaps": [],
    "writable": {},
    "lint_findings": [],
    "proposals": [],
    "cached": [],
    "degraded": False,
}


def header(log):
    return (
        "import json\n"
        "LOG = " + repr(str(log)) + "\n"
        "def _log(name, *args, **kwargs):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps({'fn': name, 'args': [str(a) for a in args], "
        "'kwargs': {k: str(v) for k, v in kwargs.items()}}) + '\\n')\n"
    )


def write_module(root, slug, source):
    d = root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (slug.replace("-", "_") + ".py")).write_text(source, encoding="utf-8")


def write_fixture(root):
    comp = root / "specs" / "components" / "foo"
    (comp / "requirements").mkdir(parents=True, exist_ok=True)
    (comp / "acceptance").mkdir(parents=True, exist_ok=True)
    (comp / "interface").mkdir(parents=True, exist_ok=True)
    (comp / "component.md").write_text(
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [team-a]\n"
        "depends_on: []\n"
        "sealed: true\n"
        "source_path: legacy/foo/\n"
        "---\n\n"
        "# Foo\n\n"
        "## Purpose\n\n"
        "Foo does foo.\n",
        encoding="utf-8",
    )
    (comp / "requirements" / "R-FOO-001.md").write_text(
        "# R-FOO-001\n\n**R-FOO-001** — `foo` MUST return 1.\n", encoding="utf-8")
    (comp / "acceptance" / "AC-FOO-001.md").write_text(
        "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: generated-test\n\n"
        "```gherkin\nGiven nothing\nWhen foo is called\nThen it returns 1\n```\n",
        encoding="utf-8",
    )
    (comp / "interface" / "library.md").write_text(
        "# Library\n\n`foo() -> int`\n", encoding="utf-8")


def make_repo(root, raises=False):
    root.mkdir(parents=True, exist_ok=True)
    log = root / "calls.log"
    h = header(log)
    write_fixture(root)

    write_module(root, "provenance-checker", h + (
        "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:ab'\n"
        "        self.spec_bundle_parts = " + repr({"spec": "sha256:01", "dependency_code": "sha256:02"}) + "\n"
        "        self.gate_versions = " + repr(GATE_VERSIONS) + "\n"
        "        self.assets = " + repr(ASSETS) + "\n"
        "        self.drivers = []\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key', component_id, repo_root)\n"
        "    return None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key', component_id, repo_root)\n"
        "    return _Key()\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance', component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts)\n"
        "    return " + repr(MISS) + "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance', component_id, repo_root)\n"
        "    return " + repr({"hit": False, "sealed": False, "reason": "not_sealed",
                             "verification_report": None, "license_scan": None,
                             "secret_scan": None, "owners": None, "source_hash": None,
                             "written_at": None}) + "\n"
    ))

    if raises:
        oc_body = "    raise RuntimeError('x')\n"
    else:
        oc_body = "    return " + repr(CONTRA) + "\n"
    write_module(root, "spec-reviewer", h + (
        "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        "    _log('check', targets, repo_root)\n"
        "    return " + repr(REVIEW) + "\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    return lambda term, local_text, glossary_text: None\n"
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions', component_id, repo_root)\n"
        + oc_body +
        "def main(argv=None):\n"
        "    return 0\n"
    ))

    write_module(root, "spec-bundle-assembler", h + (
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble', component_id, repo_root, mode)\n"
        "    return " + repr(SPEC_BUNDLE) + "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion', component_id, criterion_id, repo_root)\n"
        "    return " + repr(CRIT_BUNDLE) + "\n"
    ))

    write_module(root, "generation-loop", h + (
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response', "
        "'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file', 'missing_asset', 'malformed_layout')\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3, "
        "retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False, on_attempt=None):\n"
        "    _log('run_attempts', component_id, repo_root, model)\n"
        "    return " + repr(LOOP) + "\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures', model, seed, repo_root)\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n"
    ))

    write_module(root, "provenance-tracker", h + (
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record', component_id, spec_bundle_hash, repo_root)\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-a1b2c3', 'component_id': component_id, "
        "'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash, "
        "'generation': {}, 'verification': None}\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *, "
        "rerun_on_env_drift=False, rerun=None):\n"
        "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {}, "
        "'secret_scan': None, 'not_ready_reasons': []}\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
        "def main(argv=None):\n"
        "    return 0\n"
    ))

    write_module(root, "verifier-orchestrator", h + (
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify', component_id, repo_root)\n"
        "    return " + repr(VR) + "\n"
        "def main(argv=None):\n"
        "    return 0\n"
    ))

    write_module(root, "license-scanner", h + (
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan', component_id, repo_root)\n"
        "    return " + repr(LICENSE) + "\n"
        "def gate_version(repo_root):\n"
        "    return 'license_scanner@4.0.0-no-reference-corpus'\n"
        "def main(argv=None):\n"
        "    return 0\n"
    ))

    write_module(root, "secret-scanner", h + (
        "def scan(repo_root):\n"
        "    _log('secret_scan', repo_root)\n"
        "    return " + repr(SECRET) + "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    _log('secret_scan_files', repo_root)\n"
        "    return " + repr(SECRET) + "\n"
        "def gate_version(repo_root):\n"
        "    return 'secret_scanner@0.0.0'\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
        "def main(argv=None):\n"
        "    return 0\n"
    ))

    write_module(root, "provenance-writer", h + (
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance', component_id, repo_root)\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance', component_id, repo_root)\n"
        "    return None\n"
        "def code_files(component_id, repo_root):\n"
        "    return {}\n"
    ))
    return log


def read_calls(log):
    if not log.exists():
        return []
    out = []
    for line in log.read_text(encoding="utf-8").splitlines():
        if line.strip():
            out.append(json.loads(line)["fn"])
    return out


FORBIDDEN = ["assemble", "run_attempts", "verify", "license_scan", "secret_scan", "write_provenance"]


def test_contradiction_blocks_before_anything_else(tmp_path):
    root = tmp_path / "r1"
    log = make_repo(root)
    result = component_gate_runner.run_component_gates("comp-foo", root, "m")
    assert field(result, "blocked") is True
    assert field(result, "block_reason") == "spec_contradiction"
    assert field(result, "contradictions") == CONTRA
    calls = read_calls(log)
    assert "open_contradictions" in calls
    for name in FORBIDDEN:
        assert name not in calls, name + " was called: " + repr(calls)


def test_cli_prints_contradiction_and_returns_1(tmp_path, capsys):
    root = tmp_path / "r2"
    log = make_repo(root)
    code = component_gate_runner.main(
        ["generate", "comp-foo", "--model=m", "--repo-root", str(root)])
    captured = capsys.readouterr()
    text = captured.out + captured.err
    assert code == 1
    assert "spec_contradiction" in text
    assert "AC-FOO-001: contradiction: two vs three" in text
    calls = read_calls(log)
    for name in FORBIDDEN:
        assert name not in calls, name + " was called: " + repr(calls)


def test_allow_gaps_goes_on(tmp_path):
    root = tmp_path / "r3"
    log = make_repo(root)
    result = component_gate_runner.run_component_gates(
        "comp-foo", root, "m", allow_gaps=True)
    calls = read_calls(log)
    assert calls.count("run_attempts") == 1
    assert field(result, "contradictions") == CONTRA


def test_raising_open_contradictions_goes_on(tmp_path):
    root = tmp_path / "r4"
    log = make_repo(root, raises=True)
    result = component_gate_runner.run_component_gates("comp-foo", root, "m")
    calls = read_calls(log)
    assert "open_contradictions" in calls
    assert calls.count("run_attempts") == 1
    assert field(result, "contradictions") == []