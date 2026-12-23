# hotdocs-criterion: sha256:0db2e343308c864535375c4c4ac34eaed2d309edd09b850c49c746b8c74b8c92
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _gen_result(tag, files):
    return {
        "component_id": "comp-foo",
        "spec_bundle_hash": "sha256:k",
        "model": "m-test",
        "prompt_version": "pv-" + tag,
        "cache_hit": False,
        "files": files,
        "model_call_error": None,
        "refused": None,
        "retry_feedback": None,
        "mode": "single",
        "transcript_sha256": None,
        "turns": 1,
        "tool_calls": 0,
        "isolation": None,
    }


def _report(tag, overall):
    return {
        "component_id": "comp-foo",
        "criteria": [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled",
             "result": "pass" if overall == "pass" else "fail"},
        ],
        "requirement_results": {"R-FOO-001": "pass" if overall == "pass" else "fail"},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": 0.9,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 10,
        "mutation_killed": 9,
        "mutation_survivors": ["foo.py:1: " + tag],
        "assets": [],
        "drivers": [],
        "overall": overall,
    }


def _attempt(number, outcome, overall, surface_ok):
    return {
        "number": number,
        "outcome": outcome,
        "retry_feedback": [],
        "error_category": None,
        "surface_ok": surface_ok,
        "overall": overall,
        "failed_requirements": [],
        "transcript_sha256": None,
        "reauthored_tests": [],
    }


HEADER = (
    "import json\n"
    "LOG = {log}\n"
    "def _log(fn, args):\n"
    "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(json.dumps({{'fn': fn, 'args': args}}, default=str) + '\\n')\n"
)


def _header(log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "def _log(fn, args):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps({'fn': fn, 'args': args}, default=str) + '\\n')\n"
    )


def _write(repo_root, slug, source):
    module = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(source, encoding="utf-8")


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
    "gate_version": "secret_scanner@4.0.0+detect-secrets.1.5.0",
    "flagged": False,
    "matches": [],
    "allowed": [],
    "digests": [],
    "unused_allowlist_entries": [],
    "notified": False,
    "notification_delivery_error": None,
    "cache_hit": False,
}


def build_repo(tmp_path, loop_calls, loop_result, tracker_raises):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    h = _header(log)

    comp_dir = repo_root / "specs" / "components" / "foo"
    comp_dir.mkdir(parents=True)
    (comp_dir / "component.md").write_text(
        "---\nid: comp-foo\ntitle: Foo\nstatus: draft\nowners: [team-a]\n"
        "depends_on: []\n---\n\n# Foo\n",
        encoding="utf-8",
    )

    _write(repo_root, "provenance-checker", h + (
        "class _Key:\n"
        "    def __init__(self, **kw):\n"
        "        for k, v in kw.items():\n"
        "            setattr(self, k, v)\n"
        "    def __getitem__(self, name):\n"
        "        return getattr(self, name)\n"
        "    def get(self, name, default=None):\n"
        "        return getattr(self, name, default)\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key', {'component_id': component_id})\n"
        "    return None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key', {'component_id': component_id})\n"
        "    return _Key(spec_bundle_hash='sha256:k',\n"
        "                spec_bundle_parts={'spec': 'sha256:s', 'dependency_code': 'sha256:d'},\n"
        "                gate_versions={'compiler': 'c@1', 'generated_test': 'g@1', 'verifier': 'v@1',\n"
        "                               'license_scanner': 'l@1', 'secret_scanner': 's@1', 'generator': 'gen@1+v1'},\n"
        "                assets=[], drivers=[])\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance', {'component_id': component_id, 'spec_bundle_hash': spec_bundle_hash})\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'environment_changes': [],\n"
        "            'environment_error': None, 'code_changes': []}\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance', {'component_id': component_id})\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None,\n"
        "            'source_hash': None, 'written_at': None}\n"
    ))

    _write(repo_root, "spec-reviewer", h + (
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions', {'component_id': component_id})\n"
        "    return []\n"
        "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        "    raise AssertionError('check must not be called')\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    return lambda term, local_text, glossary_text: None\n"
        "def main(argv=None):\n"
        "    return 0\n"
    ))

    _write(repo_root, "spec-bundle-assembler", h + (
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble', {'component_id': component_id, 'mode': mode})\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:k', 'spec': '',\n"
        "            'interface': '', 'constraints': '', 'dependency_interfaces': {},\n"
        "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
        "            'hint_code': None,\n"
        "            'spec_bundle_parts': {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}}\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    raise AssertionError('assemble_criterion must not be called')\n"
    ))

    _write(repo_root, "generation-loop", h + (
        "LOOP_CALLS = " + repr(loop_calls) + "\n"
        "LOOP_RESULT = " + repr(loop_result) + "\n"
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None,\n"
        "                 allow_unisolated_exec=False, on_attempt=None):\n"
        "    _log('run_attempts', {'component_id': component_id})\n"
        "    for attempt, gen, rep in LOOP_CALLS:\n"
        "        on_attempt(attempt, gen, rep)\n"
        "    return LOOP_RESULT\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures', {})\n"
        "    return (lambda bundle: None, lambda bundle: None)\n"
    ))

    tracker_body = (
        "    raise RuntimeError('write_attempt_record failed')\n"
        if tracker_raises else
        "    return {'attempt_id': '2026-01-01T00:00:00Z-abc', 'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': generation_result, 'verification': verification_report}\n"
    )
    _write(repo_root, "provenance-tracker", h + (
        "def write_attempt_record(component_id, generation_result, verification_report,\n"
        "                         spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record', {'component_id': component_id,\n"
        "         'generation_result': generation_result,\n"
        "         'verification_report': verification_report,\n"
        "         'spec_bundle_hash': spec_bundle_hash})\n"
        + tracker_body +
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
        "                    rerun_on_env_drift=False, rerun=None):\n"
        "    raise AssertionError('check_readiness must not be called')\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    ))

    _write(repo_root, "verifier-orchestrator", h + (
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify', {'component_id': component_id})\n"
        "    raise AssertionError('verify must not be called on this path')\n"
    ))

    _write(repo_root, "license-scanner", h + (
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan', {'component_id': component_id})\n"
        "    return " + repr(LICENSE) + "\n"
        "def gate_version(repo_root):\n"
        "    return " + repr(LICENSE["gate_version"]) + "\n"
    ))

    _write(repo_root, "secret-scanner", h + (
        "def scan(repo_root):\n"
        "    _log('secret_scan', {})\n"
        "    return " + repr(SECRET) + "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    return " + repr(SECRET) + "\n"
        "def gate_version(repo_root):\n"
        "    return " + repr(SECRET["gate_version"]) + "\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    ))

    _write(repo_root, "provenance-writer", h + (
        "class InvalidSealedInputError(Exception):\n"
        "    pass\n"
        "class MissingInputError(Exception):\n"
        "    pass\n"
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance', {'component_id': component_id})\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance', {'component_id': component_id})\n"
        "    return None\n"
        "def code_files(component_id, repo_root):\n"
        "    return {}\n"
    ))

    return repo_root, log


def read_log(log):
    if not log.exists():
        return []
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_on_attempt_writes_one_record_per_attempt_with_key_hash(tmp_path):
    G1 = _gen_result("g1", {"foo.py": "x = 1\n"})
    G2 = _gen_result("g2", {"foo.py": "x = 2\n"})
    R2 = _report("r2", "pass")
    a1 = _attempt(1, "generation_failed", None, None)
    a2 = _attempt(2, "passed", "pass", True)
    loop_calls = [(a1, G1, None), (a2, G2, R2)]
    loop_result = {
        "passed": True,
        "stop_reason": "passed",
        "attempts": [a1, a2],
        "generation_result": G2,
        "verification_report": R2,
        "surface_report": {"ok": True, "findings": []},
    }
    repo_root, log = build_repo(tmp_path, loop_calls, loop_result, tracker_raises=False)

    component_gate_runner.run_component_gates("comp-foo", repo_root, "m-test")

    records = [e["args"] for e in read_log(log) if e["fn"] == "write_attempt_record"]
    assert len(records) == 2
    first, second = records
    assert first["component_id"] == "comp-foo"
    assert first["generation_result"] == G1
    assert first["verification_report"] is None
    assert first["spec_bundle_hash"] == "sha256:k"
    assert second["component_id"] == "comp-foo"
    assert second["generation_result"] == G2
    assert second["verification_report"] == R2
    assert second["spec_bundle_hash"] == "sha256:k"


def test_write_attempt_record_exception_does_not_change_result(tmp_path):
    G = _gen_result("g", {"foo.py": "x = 1\n"})
    R = _report("r", "pass")
    a1 = _attempt(1, "passed", "pass", True)
    loop_calls = [(a1, G, R)]
    loop_result = {
        "passed": True,
        "stop_reason": "passed",
        "attempts": [a1],
        "generation_result": G,
        "verification_report": R,
        "surface_report": {"ok": True, "findings": []},
    }
    repo_root, log = build_repo(tmp_path, loop_calls, loop_result, tracker_raises=True)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m-test")

    assert field(result, "blocked") is False
    records = [e for e in read_log(log) if e["fn"] == "write_attempt_record"]
    assert len(records) == 1