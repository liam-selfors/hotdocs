# hotdocs-criterion: sha256:3f0a33192226b5db9c68d70ec2630ed5be245ab782597ca3e9f6a92fb89d85d1
import json
from pathlib import Path

import pytest

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


HEADER = (
    "import json\n"
    "from types import SimpleNamespace\n"
    "LOG = __LOG__\n"
    "def _log(name, **kw):\n"
    "    entry = dict(kw)\n"
    "    entry['call'] = name\n"
    "    with open(LOG, 'a') as fh:\n"
    "        fh.write(json.dumps(entry, default=repr) + '\\n')\n"
    "def _f(v, n):\n"
    "    if isinstance(v, dict):\n"
    "        return v.get(n)\n"
    "    return getattr(v, n, None)\n"
)

VERIFICATION_REPORT_SRC = (
    "def _report(component_id):\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'criteria': [],\n"
    "        'requirement_results': {},\n"
    "        'interface_drift': False,\n"
    "        'interface_drift_findings': [],\n"
    "        'mutation_score': 0.95,\n"
    "        'mutation_error': None,\n"
    "        'mutation_threshold': 0.8,\n"
    "        'mutation_mutants': 20,\n"
    "        'mutation_killed': 19,\n"
    "        'mutation_survivors': [],\n"
    "        'assets': [],\n"
    "        'drivers': [],\n"
    "        'overall': 'pass',\n"
    "    }\n"
)

PROVENANCE_CHECKER_SRC = (
    "REASON = __REASON__\n"
    "def current_sealed_key(component_id, repo_root):\n"
    "    _log('current_sealed_key', component_id=component_id)\n"
    "    return None\n"
    "def current_provenance_key(component_id, repo_root):\n"
    "    _log('current_provenance_key', component_id=component_id)\n"
    "    return SimpleNamespace(\n"
    "        spec_bundle_hash='sha256:k',\n"
    "        spec_bundle_parts={'spec': 'sha256:s', 'dependency_code': 'sha256:d'},\n"
    "        gate_versions={'verifier': 'v@2'},\n"
    "        assets=[],\n"
    "        drivers=[],\n"
    "    )\n"
    "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
    "    _log('check_provenance', component_id=component_id,\n"
    "         spec_bundle_hash=spec_bundle_hash, gate_versions=gate_versions)\n"
    "    return {\n"
    "        'hit': False,\n"
    "        'reason': REASON,\n"
    "        'verification_report': None,\n"
    "        'license_scan': None,\n"
    "        'secret_scan': None,\n"
    "        'environment_changes': [],\n"
    "        'environment_error': None,\n"
    "        'code_changes': [],\n"
    "        'notes': [],\n"
    "    }\n"
    "def check_sealed_provenance(component_id, repo_root):\n"
    "    _log('check_sealed_provenance', component_id=component_id)\n"
    "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed',\n"
    "            'verification_report': None, 'license_scan': None,\n"
    "            'secret_scan': None, 'owners': None, 'source_hash': None,\n"
    "            'written_at': None}\n"
)

ASSEMBLER_SRC = (
    "class PreconditionFailure(Exception):\n"
    "    pass\n"
    "def assemble(component_id, repo_root, mode='cold'):\n"
    "    _log('assemble', component_id=component_id, mode=mode)\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'spec_bundle_hash': 'sha256:k',\n"
    "        'spec': '', 'interface': '', 'constraints': '',\n"
    "        'dependency_interfaces': {}, 'dependency_context': {},\n"
    "        'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
    "        'hint_code': None,\n"
    "        'spec_bundle_parts': {'spec': 'sha256:s', 'dependency_code': 'sha256:d'},\n"
    "    }\n"
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    _log('assemble_criterion', component_id=component_id, criterion_id=criterion_id)\n"
    "    return {'component_id': component_id, 'criterion_id': criterion_id,\n"
    "            'covers': '', 'criterion_text': '', 'requirement_text': '',\n"
    "            'interface': '', 'glossary': '', 'dependency_interfaces': {},\n"
    "            'testing': '', 'fixtures': {}}\n"
)

GENERATION_LOOP_SRC = (
    "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
    "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
    "                      'missing_asset', 'malformed_layout')\n"
    "def make_closures(model, seed, repo_root, llm_backend=None):\n"
    "    _log('make_closures', model=model, seed=seed)\n"
    "    def test_author(bundle):\n"
    "        return {'model_call_error': None, 'file': None}\n"
    "    def judge(bundle):\n"
    "        return {'result': 'pass', 'rationale': ''}\n"
    "    return (test_author, judge)\n"
    "def run_attempts(component_id, bundle, repo_root, model, *, mode='single',\n"
    "                 max_attempts=3, retry_feedback=None, seed=0, llm_backend=None,\n"
    "                 allow_unisolated_exec=False, on_attempt=None):\n"
    "    _log('run_attempts', component_id=component_id, model=model)\n"
    "    gen = {\n"
    "        'component_id': component_id,\n"
    "        'spec_bundle_hash': 'sha256:k',\n"
    "        'model': model,\n"
    "        'prompt_version': 'v1',\n"
    "        'cache_hit': False,\n"
    "        'files': {'foo.py': 'X = 1\\n'},\n"
    "        'model_call_error': None,\n"
    "        'refused': None,\n"
    "        'retry_feedback': None,\n"
    "        'mode': 'single',\n"
    "        'transcript_sha256': None,\n"
    "        'turns': 1,\n"
    "        'tool_calls': 0,\n"
    "        'isolation': None,\n"
    "    }\n"
    "    return {\n"
    "        'passed': True,\n"
    "        'stop_reason': 'passed',\n"
    "        'attempts': [{'number': 1, 'outcome': 'passed', 'retry_feedback': [],\n"
    "                      'error_category': None, 'surface_ok': True, 'overall': 'pass',\n"
    "                      'failed_requirements': [], 'transcript_sha256': None,\n"
    "                      'reauthored_tests': []}],\n"
    "        'generation_result': gen,\n"
    "        'verification_report': _report(component_id),\n"
    "        'surface_report': {'ok': True, 'findings': []},\n"
    "    }\n"
)

TRACKER_SRC = (
    "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
    "    _log('write_attempt_record', component_id=component_id)\n"
    "    return {'attempt_id': '2026-01-01T00:00:00Z-aaaaaa', 'component_id': component_id,\n"
    "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
    "            'generation': {}, 'verification': None}\n"
)

VERIFIER_SRC = (
    "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
    "DEFAULT_TEST_TIMEOUT = 300.0\n"
    "def verify(component_id, repo_root, judge=None, test_author=None):\n"
    "    _log('verify', component_id=component_id)\n"
    "    return _report(component_id)\n"
)

LICENSE_SRC = (
    "def gate_version(repo_root):\n"
    "    return 'license_scanner@4.0.0-no-reference-corpus'\n"
    "def scan(component_id, repo_root):\n"
    "    _log('license_scan', component_id=component_id)\n"
    "    return {'component_id': component_id,\n"
    "            'gate_version': 'license_scanner@4.0.0-no-reference-corpus',\n"
    "            'evaluated': False, 'reason': 'no-reference-corpus',\n"
    "            'similarity_score': None, 'block_threshold': None,\n"
    "            'blocked': False, 'matches': [], 'notified': False,\n"
    "            'notification_delivery_error': None, 'cache_hit': False}\n"
)

SECRET_SRC = (
    "def gate_version(repo_root):\n"
    "    return 'secret_scanner@4.0.0+detect-secrets.1.5.0'\n"
    "def scan(repo_root):\n"
    "    _log('secret_scan')\n"
    "    return {'scope': 'full', 'gate_version': 'secret_scanner@4.0.0+detect-secrets.1.5.0',\n"
    "            'flagged': False, 'matches': [], 'allowed': [], 'digests': [],\n"
    "            'unused_allowlist_entries': [], 'notified': False,\n"
    "            'notification_delivery_error': None, 'cache_hit': False}\n"
    "def scan_files(paths, repo_root=None):\n"
    "    return scan(repo_root)\n"
    "def propose(repo_root):\n"
    "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
)

WRITER_SRC = (
    "def write_provenance(component_id, inputs, repo_root):\n"
    "    gen = _f(inputs, 'generation_result')\n"
    "    _log('write_provenance', component_id=component_id,\n"
    "         spec_bundle_hash=_f(gen, 'spec_bundle_hash'),\n"
    "         gate_versions=_f(inputs, 'gate_versions'))\n"
    "    return None\n"
    "def write_sealed_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_sealed_provenance', component_id=component_id)\n"
    "    return None\n"
    "def code_files(component_id, repo_root):\n"
    "    return {}\n"
)

REVIEWER_SRC = (
    "def open_contradictions(component_id, repo_root):\n"
    "    _log('open_contradictions', component_id=component_id)\n"
    "    return []\n"
)


def _write_fake(repo_root, slug, body, log_path, extra=""):
    module = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    src = HEADER.replace("__LOG__", repr(str(log_path))) + extra + body
    (d / (module + ".py")).write_text(src)


def _setup(repo_root, reason):
    log_path = repo_root / "calls.log"
    log_path.write_text("")
    _write_fake(
        repo_root,
        "provenance-checker",
        PROVENANCE_CHECKER_SRC.replace("__REASON__", repr(reason)),
        log_path,
    )
    _write_fake(repo_root, "spec-bundle-assembler", ASSEMBLER_SRC, log_path)
    _write_fake(repo_root, "generation-loop", GENERATION_LOOP_SRC, log_path,
                extra=VERIFICATION_REPORT_SRC)
    _write_fake(repo_root, "provenance-tracker", TRACKER_SRC, log_path)
    _write_fake(repo_root, "verifier-orchestrator", VERIFIER_SRC, log_path,
                extra=VERIFICATION_REPORT_SRC)
    _write_fake(repo_root, "license-scanner", LICENSE_SRC, log_path)
    _write_fake(repo_root, "secret-scanner", SECRET_SRC, log_path)
    _write_fake(repo_root, "provenance-writer", WRITER_SRC, log_path)
    _write_fake(repo_root, "spec-reviewer", REVIEWER_SRC, log_path)

    manifest = {
        "spec_bundle_hash": "sha256:old",
        "spec_bundle_parts": {"spec": "sha256:s", "dependency_code": "sha256:d"},
        "model_pin": "m0",
        "prompt_version": "v9",
        "retry_feedback": None,
        "generation": {
            "mode": "agentic",
            "generator_version": "g@1",
            "transcript_sha256": None,
            "turns": 4,
            "tool_calls": 7,
            "isolation": "seatbelt",
        },
        "attempts": 2,
        "attempt_history": [{"number": 1, "outcome": "passed"}],
    }
    (repo_root / "gen" / "foo").mkdir(parents=True, exist_ok=True)
    (repo_root / "gen" / "foo" / ".provenance.json").write_text(json.dumps(manifest))
    return log_path


def _calls(log_path):
    out = []
    for line in log_path.read_text().splitlines():
        if line.strip():
            out.append(json.loads(line))
    return out


def _named(calls, name):
    return [c for c in calls if c["call"] == name]


@pytest.mark.parametrize("reason", ["hash formula differs", "gates differ"])
def test_listed_reason_is_reverified(tmp_path, reason):
    repo_root = tmp_path
    log_path = _setup(repo_root, reason)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    calls = _calls(log_path)
    assert len(_named(calls, "verify")) == 1
    assert _named(calls, "run_attempts") == []
    assert _named(calls, "assemble") == []
    writes = _named(calls, "write_provenance")
    assert len(writes) == 1
    assert writes[0]["spec_bundle_hash"] == "sha256:k"
    assert writes[0]["gate_versions"] == {"verifier": "v@2"}
    assert field(result, "reverified") is True


def test_gate_versions_differ_is_not_reverified(tmp_path):
    repo_root = tmp_path
    log_path = _setup(repo_root, "gate_versions differ")

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    calls = _calls(log_path)
    assert _named(calls, "verify") == []
    assert len(_named(calls, "run_attempts")) == 1
    assert field(result, "reverified") is False