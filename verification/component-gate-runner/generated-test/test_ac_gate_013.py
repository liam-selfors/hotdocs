# hotdocs-criterion: sha256:f69d3e9ac9ed7b0e936e73039ee79090ebd4f63f0ec9d21baa76078cf1589495
import json
from pathlib import Path

import pytest

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


PRELUDE = (
    "import json\n"
    "\n"
    "def _log(name, **kw):\n"
    "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(json.dumps({'call': name, 'args': kw}, default=repr) + '\\n')\n"
    "\n"
    "def _f(v, n):\n"
    "    if isinstance(v, dict):\n"
    "        return v.get(n)\n"
    "    return getattr(v, n, None)\n"
    "\n"
    "def _V(cid):\n"
    "    return {'component_id': cid, 'criteria': [], 'requirement_results': {},\n"
    "            'interface_drift': False, 'interface_drift_findings': [],\n"
    "            'mutation_score': 1.0, 'mutation_error': None, 'mutation_threshold': 0.8,\n"
    "            'mutation_mutants': 10, 'mutation_killed': 10, 'mutation_survivors': [],\n"
    "            'assets': [], 'drivers': [], 'containment': 'contained by the caller',\n"
    "            'overall': 'pass'}\n"
    "\n"
    "def _L(cid):\n"
    "    return {'component_id': cid, 'gate_version': 'ls@1', 'evaluated': False,\n"
    "            'reason': 'no-reference-corpus', 'similarity_score': None,\n"
    "            'block_threshold': None, 'blocked': False, 'matches': [],\n"
    "            'notified': False, 'notification_delivery_error': None, 'cache_hit': False}\n"
    "\n"
    "def _S():\n"
    "    return {'scope': 'full', 'gate_version': 'ss@1', 'flagged': False, 'matches': [],\n"
    "            'allowed': [], 'digests': [], 'unused_allowlist_entries': [],\n"
    "            'notified': False, 'notification_delivery_error': None, 'cache_hit': False}\n"
    "\n"
)

PROVENANCE_CHECKER = (
    "class Key:\n"
    "    def __init__(self):\n"
    "        self.spec_bundle_hash = 'sha256:k'\n"
    "        self.spec_bundle_parts = {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}\n"
    "        self.gate_versions = {'verifier': 'v@2'}\n"
    "        self.assets = []\n"
    "        self.drivers = []\n"
    "        self.indirect_code = {}\n"
    "        self.testing_hash = 'sha256:e'\n"
    "\n"
    "def current_sealed_key(component_id, repo_root):\n"
    "    _log('current_sealed_key', component_id=component_id)\n"
    "    return None\n"
    "\n"
    "def current_provenance_key(component_id, repo_root):\n"
    "    _log('current_provenance_key', component_id=component_id)\n"
    "    return Key()\n"
    "\n"
    "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
    "    _log('check_provenance', component_id=component_id)\n"
    "    return {'hit': False, 'reason': REASON, 'verification_report': None,\n"
    "            'license_scan': None, 'secret_scan': None, 'environment_changes': [],\n"
    "            'environment_error': None, 'code_changes': [], 'notes': []}\n"
    "\n"
    "def check_sealed_provenance(component_id, repo_root):\n"
    "    _log('check_sealed_provenance', component_id=component_id)\n"
    "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed',\n"
    "            'verification_report': None, 'license_scan': None, 'secret_scan': None,\n"
    "            'owners': None, 'source_hash': None, 'written_at': None}\n"
)

SPEC_BUNDLE_ASSEMBLER = (
    "class PreconditionFailure(Exception):\n"
    "    pass\n"
    "\n"
    "def assemble(component_id, repo_root, mode='cold'):\n"
    "    _log('assemble', component_id=component_id, mode=mode)\n"
    "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:k', 'spec': '',\n"
    "            'interface': '', 'constraints': '', 'dependency_interfaces': {},\n"
    "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {},\n"
    "            'glossary': '', 'hint_code': None,\n"
    "            'spec_bundle_parts': {'spec': 'sha256:s', 'dependency_code': 'sha256:d'},\n"
    "            'indirect_code': {}, 'testing_hash': 'sha256:e'}\n"
    "\n"
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    _log('assemble_criterion', component_id=component_id, criterion_id=criterion_id)\n"
    "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',\n"
    "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
    "            'dependency_interfaces': {}, 'testing': '', 'fixtures': {}}\n"
    "\n"
    "def criterion_headers(component_id, repo_root):\n"
    "    _log('criterion_headers', component_id=component_id)\n"
    "    return {}\n"
)

GENERATION_LOOP = (
    "def make_closures(model, seed, repo_root, llm_backend=None):\n"
    "    _log('make_closures', model=model, seed=seed)\n"
    "    def test_author(bundle):\n"
    "        return {'model_call_error': None, 'file': None}\n"
    "    def judge(bundle):\n"
    "        return {'result': 'pass', 'rationale': None}\n"
    "    return (test_author, judge)\n"
    "\n"
    "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
    "                 retry_feedback=None, seed=0, llm_backend=None,\n"
    "                 allow_unisolated_exec=False, on_attempt=None):\n"
    "    _log('run_attempts', component_id=component_id, model=model)\n"
    "    gr = {'component_id': component_id, 'spec_bundle_hash': 'sha256:h', 'model': 'm',\n"
    "          'prompt_version': 'v1', 'cache_hit': False, 'files': {'foo.py': 'x = 1\\n'},\n"
    "          'model_call_error': None, 'refused': None, 'retry_feedback': None,\n"
    "          'mode': 'single', 'transcript_sha256': None, 'turns': 1, 'tool_calls': 0,\n"
    "          'isolation': None}\n"
    "    return {'passed': True, 'stop_reason': 'passed',\n"
    "            'attempts': [{'number': 1, 'outcome': 'passed', 'retry_feedback': [],\n"
    "                          'error_category': None, 'surface_ok': True, 'overall': 'pass',\n"
    "                          'failed_requirements': [], 'transcript_sha256': None,\n"
    "                          'reauthored_tests': []}],\n"
    "            'generation_result': gr, 'verification_report': _V(component_id),\n"
    "            'surface_report': {'ok': True, 'findings': []}}\n"
)

VERIFIER_ORCHESTRATOR = (
    "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
    "DEFAULT_TEST_TIMEOUT = 300.0\n"
    "\n"
    "def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):\n"
    "    _log('verify', component_id=component_id, mutate=mutate,\n"
    "         has_judge=judge is not None, has_test_author=test_author is not None)\n"
    "    return _V(component_id)\n"
)

LICENSE_SCANNER = (
    "def scan(component_id, repo_root):\n"
    "    _log('license_scan', component_id=component_id)\n"
    "    return _L(component_id)\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return 'ls@1'\n"
)

SECRET_SCANNER = (
    "def scan(repo_root):\n"
    "    _log('secret_scan')\n"
    "    return _S()\n"
    "\n"
    "def scan_files(paths, repo_root=None):\n"
    "    _log('scan_files')\n"
    "    r = _S()\n"
    "    r['scope'] = 'precommit'\n"
    "    return r\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return 'ss@1'\n"
    "\n"
    "def propose(repo_root):\n"
    "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
)

PROVENANCE_WRITER = (
    "def write_provenance(component_id, inputs, repo_root):\n"
    "    gr = _f(inputs, 'generation_result')\n"
    "    _log('write_provenance', component_id=component_id,\n"
    "         spec_bundle_hash=_f(gr, 'spec_bundle_hash'),\n"
    "         gate_versions=_f(inputs, 'gate_versions'))\n"
    "    return None\n"
    "\n"
    "def write_sealed_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_sealed_provenance', component_id=component_id)\n"
    "    return None\n"
    "\n"
    "def code_files(component_id, repo_root):\n"
    "    return {}\n"
)

PROVENANCE_TRACKER = (
    "def write_attempt_record(component_id, generation_result, verification_report,\n"
    "                         spec_bundle_hash, repo_root):\n"
    "    _log('write_attempt_record', component_id=component_id)\n"
    "    return {'attempt_id': '2026-01-01T00:00:00Z-aaaaaa', 'component_id': component_id,\n"
    "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
    "            'generation': {}, 'verification': None}\n"
    "\n"
    "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None,\n"
    "                    *, rerun_on_env_drift=False, rerun=None):\n"
    "    _log('check_readiness')\n"
    "    return {'scope': 'whole-corpus', 'ready': True, 'components': {},\n"
    "            'capabilities': {}, 'secret_scan': None, 'not_ready_reasons': [], 'notes': []}\n"
    "\n"
    "def last_requirement_failures(component_id, repo_root):\n"
    "    return []\n"
)

SPEC_REVIEWER = (
    "def open_contradictions(component_id, repo_root):\n"
    "    _log('open_contradictions', component_id=component_id)\n"
    "    return []\n"
)

MODULES = {
    "provenance-checker": PROVENANCE_CHECKER,
    "spec-bundle-assembler": SPEC_BUNDLE_ASSEMBLER,
    "generation-loop": GENERATION_LOOP,
    "verifier-orchestrator": VERIFIER_ORCHESTRATOR,
    "license-scanner": LICENSE_SCANNER,
    "secret-scanner": SECRET_SCANNER,
    "provenance-writer": PROVENANCE_WRITER,
    "provenance-tracker": PROVENANCE_TRACKER,
    "spec-reviewer": SPEC_REVIEWER,
}


def build_repo(tmp_path, reason):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    log.write_text("", encoding="utf-8")
    for slug, body in MODULES.items():
        d = repo_root / "gen" / slug
        d.mkdir(parents=True)
        src = (
            "LOG = " + repr(str(log)) + "\n"
            + "REASON = " + repr(reason) + "\n"
            + PRELUDE
            + body
        )
        (d / (slug.replace("-", "_") + ".py")).write_text(src, encoding="utf-8")
    manifest = {
        "model_pin": "m0",
        "prompt_version": "v9",
        "retry_feedback": None,
        "attempts": 2,
        "attempt_history": [{"number": 1, "outcome": "passed"}],
        "generation": {
            "mode": "agentic",
            "generator_version": "g@1",
            "transcript_sha256": None,
            "turns": 4,
            "tool_calls": 7,
            "isolation": "seatbelt",
        },
    }
    foo = repo_root / "gen" / "foo"
    foo.mkdir(parents=True)
    (foo / ".provenance.json").write_text(json.dumps(manifest), encoding="utf-8")
    return repo_root, log


def read_calls(log):
    out = []
    for line in log.read_text(encoding="utf-8").splitlines():
        if line.strip():
            out.append(json.loads(line))
    return out


def calls_named(calls, name):
    return [c for c in calls if c["call"] == name]


@pytest.mark.parametrize("reason", ["hash formula differs", "gates differ"])
def test_listed_reason_is_reverified_without_generation(tmp_path, reason):
    repo_root, log = build_repo(tmp_path, reason)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    calls = read_calls(log)
    assert len(calls_named(calls, "verify")) == 1
    assert calls_named(calls, "run_attempts") == []
    assert calls_named(calls, "assemble") == []
    writes = calls_named(calls, "write_provenance")
    assert len(writes) == 1
    assert writes[0]["args"]["spec_bundle_hash"] == "sha256:k"
    assert writes[0]["args"]["gate_versions"] == {"verifier": "v@2"}
    assert field(result, "reverified") is True


def test_gate_versions_differ_proceeds_as_miss(tmp_path):
    repo_root, log = build_repo(tmp_path, "gate_versions differ")

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    calls = read_calls(log)
    assert calls_named(calls, "verify") == []
    assert len(calls_named(calls, "run_attempts")) == 1
    assert field(result, "reverified") is False