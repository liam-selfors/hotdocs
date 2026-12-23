# hotdocs-criterion: sha256:343ed86e6d92168e8e5512e96e412ef987c03affe6bb8160403959d2631d1341
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


LOG_HELPER = (
    "import json\n"
    "def _log(name, **kw):\n"
    "    with open(LOG_PATH, 'a') as fh:\n"
    "        fh.write(json.dumps({'call': name, 'args': {k: repr(v) for k, v in kw.items()}}) + '\\n')\n"
)


def _write_module(repo_root, slug, source, log_path):
    module_name = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    text = "LOG_PATH = " + repr(str(log_path)) + "\n" + LOG_HELPER + source
    (d / (module_name + ".py")).write_text(text)


def _build_fixture(repo_root, log_path):
    comp = repo_root / "specs" / "components" / "foo"
    (comp / "requirements").mkdir(parents=True)
    (comp / "acceptance").mkdir(parents=True)
    (comp / "interface").mkdir(parents=True)
    (comp / "component.md").write_text(
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n\n# Foo\n\n## Purpose\n\nA fixture component.\n"
    )
    (comp / "requirements" / "R-FOO-001.md").write_text(
        "# R-FOO-001\n\n**R-FOO-001** — foo MUST do a thing.\n"
    )
    (comp / "acceptance" / "AC-FOO-001.md").write_text(
        "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: generated-test\n\n"
        "```gherkin\nGiven x\nWhen y\nThen z\n```\n"
    )

    pc = (
        "class _Obj:\n"
        "    def __init__(self, **kw):\n"
        "        self.__dict__.update(kw)\n"
        "    def __getitem__(self, k):\n"
        "        return self.__dict__[k]\n"
        "    def get(self, k, d=None):\n"
        "        return self.__dict__.get(k, d)\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key', component_id=component_id)\n"
        "    return None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key', component_id=component_id)\n"
        "    return _Obj(\n"
        "        spec_bundle_hash='sha256:abc',\n"
        "        spec_bundle_parts={'spec': 'sha256:01', 'dependency_code': 'sha256:02'},\n"
        "        gate_versions={'compiler': 'criterion-compiler@1.0.0', 'generated_test': 'generated_test@1.0.0',\n"
        "                       'verifier': 'verifier-orchestrator@2.0.0', 'license_scanner': 'license_scanner@4.0.0-no-reference-corpus',\n"
        "                       'secret_scanner': 'secret_scanner@0.0.0', 'generator': 'generator@3.0.0+v11'},\n"
        "        assets=[{'kind': 'python', 'path': '.', 'definition_sha256': None, 'adapter_sha256': 'sha256:03',\n"
        "                 'versions': {'python': '3.14.6'}, 'lockfile_sha256': None}],\n"
        "        drivers=[],\n"
        "    )\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance', component_id=component_id)\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'environment_changes': [],\n"
        "            'environment_error': None, 'code_changes': []}\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance', component_id=component_id)\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None, 'written_at': None}\n"
    )
    _write_module(repo_root, "provenance-checker", pc, log_path)

    sba = (
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble', component_id=component_id, mode=mode)\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:abc', 'spec': 's',\n"
        "            'interface': 'i', 'constraints': '', 'dependency_interfaces': {}, 'dependency_context': {},\n"
        "            'dependency_usage': {}, 'vars': {}, 'glossary': '', 'hint_code': None,\n"
        "            'spec_bundle_parts': {'spec': 'sha256:01', 'dependency_code': 'sha256:02'}}\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion', component_id=component_id)\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': 'R-FOO-001',\n"
        "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
        "            'dependency_interfaces': {}, 'testing': ''}\n"
    )
    _write_module(repo_root, "spec-bundle-assembler", sba, log_path)

    gl = (
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
        "    _log('run_attempts', component_id=component_id, model=model)\n"
        "    generation_result = {'component_id': component_id, 'spec_bundle_hash': 'sha256:abc',\n"
        "        'model': model, 'prompt_version': 'v12', 'cache_hit': False, 'files': {},\n"
        "        'model_call_error': {'category': 'timeout', 'message': 't'}, 'refused': None,\n"
        "        'retry_feedback': None, 'mode': 'single', 'transcript_sha256': None, 'turns': 1,\n"
        "        'tool_calls': 0, 'isolation': None}\n"
        "    attempts = [{'number': 1, 'outcome': 'generation_failed', 'retry_feedback': [],\n"
        "        'error_category': 'timeout', 'surface_ok': None, 'overall': None,\n"
        "        'failed_requirements': [], 'transcript_sha256': None, 'reauthored_tests': []}]\n"
        "    return {'passed': False, 'stop_reason': 'not_retried', 'attempts': attempts,\n"
        "            'generation_result': generation_result, 'verification_report': None,\n"
        "            'surface_report': None}\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures', model=model)\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n"
    )
    _write_module(repo_root, "generation-loop", gl, log_path)

    pt = (
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record', component_id=component_id)\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-a1b2c3', 'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': {}, 'verification': None}\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
        "                    rerun_on_env_drift=False, rerun=None):\n"
        "    _log('check_readiness')\n"
        "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
        "            'secret_scan': None, 'not_ready_reasons': []}\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    _log('last_requirement_failures', component_id=component_id)\n"
        "    return []\n"
    )
    _write_module(repo_root, "provenance-tracker", pt, log_path)

    vo = (
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify', component_id=component_id)\n"
        "    return {'component_id': component_id, 'criteria': [], 'requirement_results': {},\n"
        "            'interface_drift': False, 'interface_drift_findings': [], 'mutation_score': None,\n"
        "            'mutation_error': None, 'mutation_threshold': None, 'mutation_mutants': None,\n"
        "            'mutation_killed': None, 'mutation_survivors': [], 'assets': [], 'drivers': [],\n"
        "            'overall': 'pass'}\n"
    )
    _write_module(repo_root, "verifier-orchestrator", vo, log_path)

    ls = (
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan', component_id=component_id)\n"
        "    return {'component_id': component_id, 'gate_version': 'license_scanner@4.0.0-no-reference-corpus',\n"
        "            'evaluated': False, 'reason': 'no-reference-corpus', 'similarity_score': None,\n"
        "            'block_threshold': None, 'blocked': False, 'matches': [], 'notified': False,\n"
        "            'notification_delivery_error': None, 'cache_hit': False}\n"
        "def gate_version(repo_root):\n"
        "    return 'license_scanner@4.0.0-no-reference-corpus'\n"
    )
    _write_module(repo_root, "license-scanner", ls, log_path)

    ss = (
        "class AllowlistInvalidError(Exception):\n"
        "    pass\n"
        "def _result(scope):\n"
        "    return {'scope': scope, 'gate_version': 'secret_scanner@4.0.0+detect-secrets.1.5.0',\n"
        "            'flagged': False, 'matches': [], 'allowed': [], 'digests': [],\n"
        "            'unused_allowlist_entries': [], 'notified': False,\n"
        "            'notification_delivery_error': None, 'cache_hit': False}\n"
        "def scan(repo_root):\n"
        "    _log('secret_scan')\n"
        "    return _result('full')\n"
        "def scan_files(paths, repo_root=None):\n"
        "    _log('secret_scan_files')\n"
        "    return _result('precommit')\n"
        "def gate_version(repo_root):\n"
        "    return 'secret_scanner@4.0.0+detect-secrets.1.5.0'\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    )
    _write_module(repo_root, "secret-scanner", ss, log_path)

    pw = (
        "class MissingInputError(Exception):\n"
        "    pass\n"
        "class InvalidSealedInputError(Exception):\n"
        "    pass\n"
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance', component_id=component_id)\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance', component_id=component_id)\n"
        "    return None\n"
        "def code_files(component_id, repo_root):\n"
        "    _log('code_files', component_id=component_id)\n"
        "    return {}\n"
    )
    _write_module(repo_root, "provenance-writer", pw, log_path)

    sr = (
        "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        "    _log('check')\n"
        "    return {'targets': targets, 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
        "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    def judge(term, local_text, glossary_text):\n"
        "        return None\n"
        "    return judge\n"
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions', component_id=component_id)\n"
        "    return []\n"
        "def main(argv=None):\n"
        "    return 0\n"
    )
    _write_module(repo_root, "spec-reviewer", sr, log_path)


def _calls(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line)["call"] for line in log_path.read_text().splitlines() if line.strip()]


def test_ac_gate_003c_model_call_error_blocks_with_error_and_null_verification(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _build_fixture(repo_root, log_path)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m1")

    calls = _calls(log_path)
    assert calls.count("run_attempts") == 1
    assert "write_provenance" not in calls

    assert field(result, "blocked") is True
    assert field(result, "block_reason") == "model_call_error"
    mce = field(result, "model_call_error")
    assert mce is not None
    assert field(mce, "category") == "timeout"
    assert field(mce, "message") == "t"
    assert dict(mce) == {"category": "timeout", "message": "t"}
    assert field(result, "verification") is None