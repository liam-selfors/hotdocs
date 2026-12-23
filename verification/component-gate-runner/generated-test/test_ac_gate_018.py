# hotdocs-criterion: sha256:8301bf375b1ba10bb6a29bf236f33666f784037ae1afca157fdced37a9e73d4f
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


SPEC_HASH = "sha256:" + "a" * 64
PART_HASH = "sha256:" + "b" * 64

GATE_VERSIONS = {
    "compiler": "criterion-compiler@1.0.0",
    "generated_test": "generated_test@1.0.0",
    "verifier": "verifier-orchestrator@5.0.0",
    "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
    "secret_scanner": "secret_scanner@4.0.0+detect-secrets.1.5.0",
    "generator": "generator@3.0.0+v11",
}

KEY = {
    "spec_bundle_hash": SPEC_HASH,
    "spec_bundle_parts": {"spec": PART_HASH, "dependency_code": PART_HASH},
    "gate_versions": GATE_VERSIONS,
    "assets": [{"kind": "python", "path": ".", "definition_sha256": None,
                "adapter_sha256": PART_HASH,
                "versions": {"python": "3.12.4"}, "lockfile_sha256": None}],
    "drivers": [],
}

VERIFICATION_REPORT = {
    "component_id": "comp-foo",
    "criteria": [
        {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"},
    ],
    "requirement_results": {"R-FOO-001": "pass"},
    "interface_drift": False,
    "interface_drift_findings": [],
    "mutation_score": 0.92,
    "mutation_error": None,
    "mutation_threshold": 0.8,
    "mutation_mutants": 25,
    "mutation_killed": 23,
    "mutation_survivors": [],
    "assets": [{"kind": "python", "path": ".", "definition_sha256": None,
                "adapter_sha256": PART_HASH, "versions": {"python": "3.12.4"},
                "lockfile_sha256": None}],
    "drivers": [],
    "overall": "pass",
}


def license_scan(blocked):
    return {
        "component_id": "comp-foo",
        "gate_version": "license_scanner@4.0.3+9f2c41ab07de",
        "evaluated": True,
        "reason": None,
        "similarity_score": 0.9 if blocked else 0.1,
        "block_threshold": 0.70,
        "blocked": blocked,
        "matches": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def secret_scan(flagged):
    matches = []
    if flagged:
        matches = [{"rule_id": "AWS Access Key", "risk_tier": "high",
                    "file": "gen/foo/config.py", "line": 12}]
    return {
        "scope": "full",
        "gate_version": "secret_scanner@4.0.0+detect-secrets.1.5.0",
        "flagged": flagged,
        "matches": matches,
        "allowed": [],
        "digests": [],
        "unused_allowlist_entries": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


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

HIT = {
    "hit": True,
    "reason": None,
    "verification_report": VERIFICATION_REPORT,
    "license_scan": license_scan(False),
    "secret_scan": secret_scan(True),
    "environment_changes": [],
    "environment_error": None,
    "code_changes": [],
}

GENERATION_RESULT = {
    "component_id": "comp-foo",
    "spec_bundle_hash": SPEC_HASH,
    "model": "m",
    "prompt_version": "v12",
    "cache_hit": False,
    "files": {"foo.py": "x = 1\n"},
    "model_call_error": None,
    "refused": None,
    "retry_feedback": None,
    "mode": "single",
    "transcript_sha256": None,
    "turns": 1,
    "tool_calls": 0,
    "isolation": None,
}

LOOP_RESULT = {
    "passed": True,
    "stop_reason": "passed",
    "attempts": [
        {"number": 1, "outcome": "passed", "retry_feedback": [],
         "error_category": None, "surface_ok": True, "overall": "pass",
         "failed_requirements": [], "transcript_sha256": None,
         "reauthored_tests": []},
    ],
    "generation_result": GENERATION_RESULT,
    "verification_report": VERIFICATION_REPORT,
    "surface_report": {"ok": True, "findings": []},
}

SPEC_BUNDLE = {
    "component_id": "comp-foo",
    "spec_bundle_hash": SPEC_HASH,
    "spec": "spec",
    "interface": "interface",
    "constraints": "",
    "dependency_interfaces": {},
    "dependency_context": {},
    "dependency_usage": {},
    "vars": {},
    "glossary": "",
    "hint_code": None,
    "spec_bundle_parts": {"spec": PART_HASH, "dependency_code": PART_HASH},
}


def logger_src(log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "def _log(name, *args, **kwargs):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps({'call': name, 'args': [repr(a) for a in args],"
        " 'kwargs': sorted(kwargs)}) + '\\n')\n"
    )


def write_module(repo_root, slug, source):
    module_name = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module_name + ".py")).write_text(source, encoding="utf-8")


def build_repo(tmp_path, check_result, contradictions):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    log = logger_src(log_path)

    comp_dir = repo_root / "specs" / "components" / "foo"
    comp_dir.mkdir(parents=True)
    (comp_dir / "component.md").write_text(
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "sealed: true\n"
        "source_path: legacy/foo/\n"
        "---\n\n# Foo\n\n## Purpose\n\nFoo.\n",
        encoding="utf-8",
    )

    write_module(repo_root, "provenance-checker", log + (
        "KEY = " + repr(KEY) + "\n"
        "RESULT = " + repr(check_result) + "\n"
        "class _Obj:\n"
        "    def __init__(self, d):\n"
        "        for k, v in d.items():\n"
        "            setattr(self, k, v)\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key', component_id, repo_root)\n"
        "    return None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key', component_id, repo_root)\n"
        "    return _Obj(KEY)\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance', component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts)\n"
        "    return RESULT\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance', component_id, repo_root)\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed',\n"
        "            'verification_report': None, 'license_scan': None, 'secret_scan': None,\n"
        "            'owners': None, 'source_hash': None, 'written_at': None}\n"
    ))

    write_module(repo_root, "spec-bundle-assembler", log + (
        "BUNDLE = " + repr(SPEC_BUNDLE) + "\n"
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble', component_id, repo_root, mode)\n"
        "    return dict(BUNDLE)\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion', component_id, criterion_id, repo_root)\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id,\n"
        "            'covers': 'R-FOO-001', 'criterion_text': '', 'requirement_text': '',\n"
        "            'interface': '', 'glossary': '', 'dependency_interfaces': {}, 'testing': ''}\n"
    ))

    write_module(repo_root, "generation-loop", log + (
        "LOOP = " + repr(LOOP_RESULT) + "\n"
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "    'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "    'missing_asset', 'malformed_layout')\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None,\n"
        "                 allow_unisolated_exec=False, on_attempt=None):\n"
        "    _log('run_attempts', component_id, repo_root, model)\n"
        "    return LOOP\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures', model, seed, repo_root)\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n"
    ))

    write_module(repo_root, "provenance-tracker", log + (
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record', component_id, spec_bundle_hash, repo_root)\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-aaaaaa', 'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': {}, 'verification': None}\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
        "                    rerun_on_env_drift=False, rerun=None):\n"
        "    _log('check_readiness', repo_root)\n"
        "    return {'scope': 'whole-corpus', 'ready': True, 'components': {},\n"
        "            'capabilities': {}, 'secret_scan': None, 'not_ready_reasons': []}\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    _log('last_requirement_failures', component_id, repo_root)\n"
        "    return []\n"
    ))

    write_module(repo_root, "verifier-orchestrator", log + (
        "REPORT = " + repr(VERIFICATION_REPORT) + "\n"
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify', component_id, repo_root)\n"
        "    return REPORT\n"
    ))

    write_module(repo_root, "license-scanner", log + (
        "RESULT = " + repr(license_scan(False)) + "\n"
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan', component_id, repo_root)\n"
        "    return RESULT\n"
        "def gate_version(repo_root):\n"
        "    return RESULT['gate_version']\n"
    ))

    write_module(repo_root, "secret-scanner", log + (
        "RESULT = " + repr(secret_scan(False)) + "\n"
        "def scan(repo_root):\n"
        "    _log('secret_scan', repo_root)\n"
        "    return RESULT\n"
        "def scan_files(paths, repo_root=None):\n"
        "    _log('scan_files', paths, repo_root)\n"
        "    return RESULT\n"
        "def gate_version(repo_root):\n"
        "    return RESULT['gate_version']\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    ))

    write_module(repo_root, "provenance-writer", log + (
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance', component_id, repo_root)\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance', component_id, repo_root)\n"
        "    return None\n"
        "def code_files(component_id, repo_root):\n"
        "    _log('code_files', component_id, repo_root)\n"
        "    return {}\n"
    ))

    write_module(repo_root, "spec-reviewer", log + (
        "CONTRA = " + repr(contradictions) + "\n"
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions', component_id, repo_root)\n"
        "    return [dict(c) for c in CONTRA]\n"
        "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        "    _log('check', targets, repo_root)\n"
        "    return {'targets': list(targets), 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
        "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [],\n"
        "            'degraded': False}\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    def judge(term, local_text, glossary_text):\n"
        "        return None\n"
        "    return judge\n"
        "def main(argv=None):\n"
        "    return 0\n"
    ))

    return repo_root, log_path


def logged_calls(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line)["call"]
            for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def argv_for(repo_root, *extra):
    return ["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root)] + list(extra)


def test_passing_miss_text_layout(tmp_path, capsys):
    repo_root, log_path = build_repo(tmp_path, MISS, [])
    capsys.readouterr()
    code = component_gate_runner.main(argv_for(repo_root))
    out = capsys.readouterr().out
    assert code == 0, out
    lines = out.splitlines()
    assert lines[:4] == [
        "comp-foo: passed",
        "attempt 1: passed",
        "license_scan blocked: false",
        "secret_scan flagged: false",
    ], out
    assert "run_attempts" in logged_calls(log_path)


def test_short_circuiting_hit_text_layout(tmp_path, capsys):
    repo_root, log_path = build_repo(tmp_path, HIT, [])
    capsys.readouterr()
    code = component_gate_runner.main(argv_for(repo_root))
    out = capsys.readouterr().out
    assert code == 0, out
    lines = out.splitlines()
    assert lines[:3] == [
        "comp-foo: provenance hit",
        "license_scan blocked: false",
        "secret_scan flagged: true",
    ], out
    assert "run_attempts" not in logged_calls(log_path)


def test_spec_contradiction_text_layout(tmp_path, capsys):
    contradictions = [{"criterion_id": "AC-FOO-001", "missing": "two vs three"}]
    repo_root, log_path = build_repo(tmp_path, MISS, contradictions)
    capsys.readouterr()
    code = component_gate_runner.main(argv_for(repo_root))
    out = capsys.readouterr().out
    assert code == 1, out
    lines = out.splitlines()
    assert lines[:3] == [
        "comp-foo: spec_contradiction",
        "license_scan blocked: null",
        "secret_scan flagged: null",
    ], out
    assert "open_contradictions" in logged_calls(log_path)


def test_json_format_is_one_line(tmp_path, capsys):
    repo_root, log_path = build_repo(tmp_path, MISS, [])
    capsys.readouterr()
    code = component_gate_runner.main(argv_for(repo_root, "--format=json"))
    out = capsys.readouterr().out
    assert code == 0, out
    lines = out.splitlines()
    assert len(lines) == 1, out
    parsed = json.loads(lines[0])
    assert field(parsed, "component_id") == "comp-foo"