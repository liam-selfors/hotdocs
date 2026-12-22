# hotdocs-criterion: sha256:d8e3bbe8420a89205e1c4384da22a4734c09da2d941f46d25e08887ea4a7f70b
import json
from pathlib import Path

import pytest

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


PRELUDE = (
    "import json\n"
    "import collections.abc\n"
    "\n"
    "def _conv(v):\n"
    "    if v is None or isinstance(v, (bool, int, float, str)):\n"
    "        return v\n"
    "    if isinstance(v, collections.abc.Mapping):\n"
    "        return {str(k): _conv(x) for k, x in v.items()}\n"
    "    if isinstance(v, (list, tuple)):\n"
    "        return [_conv(x) for x in v]\n"
    "    if callable(getattr(v, 'to_dict', None)) and not isinstance(v, type):\n"
    "        try:\n"
    "            return _conv(v.to_dict())\n"
    "        except Exception:\n"
    "            pass\n"
    "    if hasattr(v, '__dict__') and not callable(v):\n"
    "        return {k: _conv(x) for k, x in vars(v).items() if not k.startswith('_') and not callable(x)}\n"
    "    return repr(v)\n"
    "\n"
    "def _log(fn, args):\n"
    "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(json.dumps({'fn': fn, 'args': _conv(args)}) + '\\n')\n"
    "\n"
)


def pass_report_src():
    return (
        "def _report():\n"
        "    return {\n"
        "        'component_id': 'comp-foo',\n"
        "        'criteria': [{'id': 'AC-FOO-001', 'covers': 'R-FOO-001', 'kind': 'compiled', 'result': 'pass'}],\n"
        "        'requirement_results': {'R-FOO-001': 'pass'},\n"
        "        'interface_drift': False,\n"
        "        'interface_drift_findings': [],\n"
        "        'mutation_score': 0.9,\n"
        "        'mutation_error': None,\n"
        "        'mutation_threshold': 0.8,\n"
        "        'mutation_mutants': 10,\n"
        "        'mutation_killed': 9,\n"
        "        'mutation_survivors': [],\n"
        "        'assets': [],\n"
        "        'drivers': [],\n"
        "        'overall': 'pass',\n"
        "    }\n"
        "\n"
    )


def write_module(repo_root, slug, body, log_path):
    module = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    src = "LOG = " + repr(str(log_path)) + "\n" + PRELUDE + body
    (d / (module + ".py")).write_text(src, encoding="utf-8")


def build_repo(repo_root, log_path, reason):
    write_module(
        repo_root,
        "provenance-checker",
        "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:k'\n"
        "        self.spec_bundle_parts = {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}\n"
        "        self.gate_versions = {'verifier': 'v@2'}\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key', {'component_id': component_id})\n"
        "    return None\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key', {'component_id': component_id})\n"
        "    return _Key()\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance', {'component_id': component_id, 'spec_bundle_hash': spec_bundle_hash, 'gate_versions': gate_versions})\n"
        "    return {'hit': False, 'reason': " + repr(reason) + ", 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'environment_changes': []}\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance', {'component_id': component_id})\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None, 'written_at': None}\n",
        log_path,
    )
    write_module(
        repo_root,
        "spec-bundle-assembler",
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble', {'component_id': component_id, 'mode': mode})\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:k', 'spec': '', 'interface': '',\n"
        "            'constraints': '', 'dependency_interfaces': {}, 'dependency_context': {},\n"
        "            'dependency_usage': {}, 'vars': {}, 'glossary': '', 'hint_code': None,\n"
        "            'spec_bundle_parts': {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}}\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion', {'component_id': component_id, 'criterion_id': criterion_id})\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',\n"
        "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
        "            'dependency_interfaces': {}, 'testing': ''}\n",
        log_path,
    )
    write_module(
        repo_root,
        "generation-loop",
        pass_report_src()
        + "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures', {'model': model, 'seed': seed})\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n"
        "\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
        "    _log('run_attempts', {'component_id': component_id, 'model': model})\n"
        "    gen = {'component_id': component_id, 'spec_bundle_hash': 'sha256:k', 'model': model,\n"
        "           'prompt_version': 'v1', 'cache_hit': False, 'files': {'foo.py': 'x = 1\\n'},\n"
        "           'model_call_error': None, 'refused': None, 'retry_feedback': None, 'mode': 'single',\n"
        "           'transcript_sha256': None, 'turns': 1, 'tool_calls': 0, 'isolation': None}\n"
        "    return {'passed': True, 'stop_reason': 'passed',\n"
        "            'attempts': [{'number': 1, 'outcome': 'passed', 'retry_feedback': [],\n"
        "                          'error_category': None, 'surface_ok': True, 'overall': 'pass',\n"
        "                          'failed_requirements': [], 'transcript_sha256': None,\n"
        "                          'reauthored_tests': []}],\n"
        "            'generation_result': gen, 'verification_report': _report(),\n"
        "            'surface_report': {'ok': True, 'findings': []}}\n",
        log_path,
    )
    write_module(
        repo_root,
        "provenance-tracker",
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record', {'component_id': component_id})\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-aaaaaa', 'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': {}, 'verification': None}\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
        "                    rerun_on_env_drift=False, rerun=None):\n"
        "    _log('check_readiness', {})\n"
        "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
        "            'secret_scan': None, 'not_ready_reasons': []}\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    _log('last_requirement_failures', {'component_id': component_id})\n"
        "    return []\n",
        log_path,
    )
    write_module(
        repo_root,
        "verifier-orchestrator",
        pass_report_src()
        + "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify', {'component_id': component_id, 'judge_given': judge is not None,\n"
        "                    'test_author_given': test_author is not None})\n"
        "    return _report()\n",
        log_path,
    )
    write_module(
        repo_root,
        "license-scanner",
        "def gate_version(repo_root):\n"
        "    return 'license_scanner@4.0.0-no-reference-corpus'\n"
        "\n"
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan', {'component_id': component_id})\n"
        "    return {'component_id': component_id, 'gate_version': 'license_scanner@4.0.0-no-reference-corpus',\n"
        "            'evaluated': False, 'reason': 'no-reference-corpus', 'similarity_score': None,\n"
        "            'block_threshold': None, 'blocked': False, 'matches': [], 'notified': False,\n"
        "            'notification_delivery_error': None, 'cache_hit': False}\n",
        log_path,
    )
    write_module(
        repo_root,
        "secret-scanner",
        "def _result():\n"
        "    return {'scope': 'full', 'gate_version': 'secret_scanner@4.0.0+detect-secrets.1.5.0',\n"
        "            'flagged': False, 'matches': [], 'allowed': [], 'digests': [],\n"
        "            'unused_allowlist_entries': [], 'notified': False,\n"
        "            'notification_delivery_error': None, 'cache_hit': False}\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'secret_scanner@4.0.0+detect-secrets.1.5.0'\n"
        "\n"
        "def scan(repo_root):\n"
        "    _log('secret_scan', {})\n"
        "    return _result()\n"
        "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    _log('secret_scan_files', {})\n"
        "    r = _result()\n"
        "    r['scope'] = 'precommit'\n"
        "    return r\n"
        "\n"
        "def propose(repo_root):\n"
        "    _log('propose', {})\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n",
        log_path,
    )
    write_module(
        repo_root,
        "provenance-writer",
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance', {'component_id': component_id, 'inputs': inputs})\n"
        "    return None\n"
        "\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance', {'component_id': component_id, 'inputs': inputs})\n"
        "    return None\n",
        log_path,
    )
    write_module(
        repo_root,
        "spec-reviewer",
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions', {'component_id': component_id})\n"
        "    return []\n"
        "\n"
        "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        "    _log('check', {'targets': targets})\n"
        "    return {'targets': targets, 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
        "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
        "\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    def judge(term, local_text, glossary_text):\n"
        "        return None\n"
        "    return judge\n"
        "\n"
        "def main(argv=None):\n"
        "    return 0\n",
        log_path,
    )

    manifest = {
        "spec_bundle_hash": "sha256:old",
        "spec_bundle_parts": {"spec": "sha256:s0", "dependency_code": "sha256:d0"},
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
        "pipeline_version": "v1",
        "gate_versions": {"verifier": "v@1"},
        "provenance_hit": False,
        "generated_at": "2026-01-01T00:00:00Z",
        "verification_run_id": "foo-attempt-2",
        "verification_report": {"overall": "pass"},
        "license_scan": {"blocked": False},
        "secret_scan": {"flagged": False},
        "assets": [],
        "drivers": [],
    }
    gen_dir = repo_root / "gen" / "foo"
    gen_dir.mkdir(parents=True, exist_ok=True)
    (gen_dir / ".provenance.json").write_text(json.dumps(manifest), encoding="utf-8")


def read_calls(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def names(calls, fn):
    return [c for c in calls if c["fn"] == fn]


@pytest.mark.parametrize("reason", ["hash formula differs", "gates differ"])
def test_listed_reason_reverifies_committed_code(tmp_path, reason):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    build_repo(repo_root, log_path, reason)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    calls = read_calls(log_path)
    assert len(names(calls, "verify")) == 1
    assert names(calls, "run_attempts") == []
    assert names(calls, "assemble") == []

    writes = names(calls, "write_provenance")
    assert len(writes) == 1
    inputs = writes[0]["args"]["inputs"]
    assert inputs["gate_versions"] == {"verifier": "v@2"}
    assert inputs["generation_result"]["spec_bundle_hash"] == "sha256:k"

    assert field(result, "reverified") is True


def test_unlisted_reason_proceeds_as_plain_miss(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    build_repo(repo_root, log_path, "gate_versions differ")

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    calls = read_calls(log_path)
    assert names(calls, "verify") == []
    assert len(names(calls, "run_attempts")) == 1
    assert field(result, "reverified") is False