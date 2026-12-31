# hotdocs-criterion: sha256:556572949707671de4779d4f0e84a2f264fc79bab29a15f1844f2f6228f7a2c2
import json
from pathlib import Path

import pytest

import component_gate_runner


F = "run(a) is documented, but gen/foo/foo.py defines run(a, repo_root)"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


PRELUDE = (
    "import json\n"
    "LOG = __LOG__\n"
    "def _log(name, *args, **kwargs):\n"
    "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(json.dumps({'call': name, 'args': [repr(a) for a in args],\n"
    "                             'kwargs': {k: repr(v) for k, v in kwargs.items()}}) + '\\n')\n"
    "\n"
    "def _V(component_id):\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'criteria': [],\n"
    "        'requirement_results': {},\n"
    "        'interface_drift': False,\n"
    "        'interface_drift_findings': [],\n"
    "        'mutation_score': 1.0,\n"
    "        'mutation_error': None,\n"
    "        'mutation_threshold': 0.8,\n"
    "        'mutation_mutants': 10,\n"
    "        'mutation_killed': 10,\n"
    "        'mutation_survivors': [],\n"
    "        'assets': [],\n"
    "        'drivers': [],\n"
    "        'containment': 'contained by the caller',\n"
    "        'overall': 'pass',\n"
    "    }\n"
    "\n"
    "def _L(component_id):\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'gate_version': 'ls@1',\n"
    "        'evaluated': False,\n"
    "        'reason': 'no-reference-corpus',\n"
    "        'similarity_score': None,\n"
    "        'block_threshold': None,\n"
    "        'blocked': False,\n"
    "        'matches': [],\n"
    "        'notified': False,\n"
    "        'notification_delivery_error': None,\n"
    "        'cache_hit': False,\n"
    "    }\n"
    "\n"
    "def _S():\n"
    "    return {\n"
    "        'scope': 'full',\n"
    "        'gate_version': 'ss@1',\n"
    "        'flagged': False,\n"
    "        'matches': [],\n"
    "        'allowed': [],\n"
    "        'digests': [],\n"
    "        'unused_allowlist_entries': [],\n"
    "        'notified': False,\n"
    "        'notification_delivery_error': None,\n"
    "        'cache_hit': False,\n"
    "    }\n"
    "\n"
)


PROVENANCE_CHECKER = (
    "class _Key:\n"
    "    def __init__(self):\n"
    "        self.spec_bundle_hash = 'sha256:h'\n"
    "        self.spec_bundle_parts = {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}\n"
    "        self.gate_versions = {'verifier': 'v@1'}\n"
    "        self.assets = []\n"
    "        self.drivers = []\n"
    "        self.indirect_code = {}\n"
    "        self.testing_hash = 'sha256:e'\n"
    "    def __getitem__(self, name):\n"
    "        return getattr(self, name)\n"
    "    def get(self, name, default=None):\n"
    "        return getattr(self, name, default)\n"
    "\n"
    "def current_sealed_key(component_id, repo_root):\n"
    "    _log('current_sealed_key', component_id, repo_root)\n"
    "    return None\n"
    "\n"
    "def current_provenance_key(component_id, repo_root):\n"
    "    _log('current_provenance_key', component_id, repo_root)\n"
    "    return _Key()\n"
    "\n"
    "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
    "    _log('check_provenance', component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts)\n"
    "    return {\n"
    "        'hit': False,\n"
    "        'reason': 'no manifest',\n"
    "        'verification_report': None,\n"
    "        'license_scan': None,\n"
    "        'secret_scan': None,\n"
    "        'environment_changes': [],\n"
    "        'environment_error': None,\n"
    "        'code_changes': [],\n"
    "        'notes': [],\n"
    "    }\n"
    "\n"
    "def check_sealed_provenance(component_id, repo_root):\n"
    "    _log('check_sealed_provenance', component_id, repo_root)\n"
    "    return {\n"
    "        'hit': False, 'sealed': False, 'reason': 'not_sealed',\n"
    "        'verification_report': None, 'license_scan': None, 'secret_scan': None,\n"
    "        'owners': None, 'source_hash': None, 'written_at': None,\n"
    "    }\n"
)


SPEC_BUNDLE_ASSEMBLER = (
    "class PreconditionFailure(Exception):\n"
    "    pass\n"
    "\n"
    "def assemble(component_id, repo_root, mode='cold'):\n"
    "    _log('assemble', component_id, repo_root, mode=mode)\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'spec_bundle_hash': 'sha256:h',\n"
    "        'spec': '',\n"
    "        'interface': '',\n"
    "        'constraints': '',\n"
    "        'dependency_interfaces': {},\n"
    "        'dependency_context': {},\n"
    "        'dependency_usage': {},\n"
    "        'vars': {},\n"
    "        'glossary': '',\n"
    "        'hint_code': None,\n"
    "        'spec_bundle_parts': {'spec': 'sha256:s', 'dependency_code': 'sha256:d'},\n"
    "        'indirect_code': {},\n"
    "        'testing_hash': 'sha256:e',\n"
    "    }\n"
    "\n"
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    _log('assemble_criterion', component_id, criterion_id, repo_root)\n"
    "    return {\n"
    "        'component_id': component_id, 'criterion_id': criterion_id,\n"
    "        'covers': 'R-FOO-001', 'criterion_text': '', 'requirement_text': '',\n"
    "        'interface': '', 'glossary': '', 'dependency_interfaces': {},\n"
    "        'testing': '', 'fixtures': {},\n"
    "    }\n"
    "\n"
    "def criterion_headers(component_id, repo_root):\n"
    "    _log('criterion_headers', component_id, repo_root)\n"
    "    return {}\n"
)


def generation_loop_source(drift):
    return (
        "DRIFT = " + repr(drift) + "\n"
        "FINDING = " + repr(F) + "\n"
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures', model, seed, repo_root, llm_backend)\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n"
        "\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None,\n"
        "                 allow_unisolated_exec=False, on_attempt=None):\n"
        "    _log('run_attempts', component_id, repo_root, model, mode=mode,\n"
        "         max_attempts=max_attempts, retry_feedback=retry_feedback, seed=seed)\n"
        "    report = _V(component_id)\n"
        "    report['overall'] = 'fail'\n"
        "    report['criteria'] = [{'id': 'AC-FOO-001', 'covers': 'R-FOO-001',\n"
        "                           'kind': 'generated-test', 'result': 'pass'}]\n"
        "    report['requirement_results'] = {'R-FOO-001': 'pass'}\n"
        "    report['mutation_score'] = 1.0\n"
        "    report['mutation_threshold'] = 0.8\n"
        "    report['mutation_error'] = None\n"
        "    if DRIFT:\n"
        "        report['interface_drift'] = True\n"
        "        report['interface_drift_findings'] = [FINDING]\n"
        "    else:\n"
        "        report['interface_drift'] = False\n"
        "        del report['interface_drift_findings']\n"
        "    generation_result = {\n"
        "        'component_id': component_id,\n"
        "        'spec_bundle_hash': 'sha256:h',\n"
        "        'model': 'm',\n"
        "        'prompt_version': 'v1',\n"
        "        'cache_hit': False,\n"
        "        'files': {'foo.py': 'x = 1\\n'},\n"
        "        'model_call_error': None,\n"
        "        'refused': None,\n"
        "        'retry_feedback': None,\n"
        "        'mode': 'single',\n"
        "        'transcript_sha256': None,\n"
        "        'turns': 1,\n"
        "        'tool_calls': 0,\n"
        "        'isolation': None,\n"
        "    }\n"
        "    attempt = {\n"
        "        'number': 1, 'outcome': 'verification_failed', 'retry_feedback': [],\n"
        "        'error_category': None, 'surface_ok': True, 'overall': 'fail',\n"
        "        'failed_requirements': [], 'transcript_sha256': None,\n"
        "        'reauthored_tests': [],\n"
        "    }\n"
        "    return {\n"
        "        'passed': False,\n"
        "        'stop_reason': 'max_attempts',\n"
        "        'attempts': [attempt],\n"
        "        'generation_result': generation_result,\n"
        "        'verification_report': report,\n"
        "        'surface_report': {'ok': True, 'findings': []},\n"
        "    }\n"
    )


PROVENANCE_TRACKER = (
    "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
    "    _log('write_attempt_record', component_id, spec_bundle_hash, repo_root)\n"
    "    return {\n"
    "        'attempt_id': '2026-01-01T00:00:00Z-aaaaaa',\n"
    "        'component_id': component_id,\n"
    "        'timestamp': '2026-01-01T00:00:00Z',\n"
    "        'spec_bundle_hash': spec_bundle_hash,\n"
    "        'generation': {},\n"
    "        'verification': None,\n"
    "    }\n"
    "\n"
    "def last_requirement_failures(component_id, repo_root):\n"
    "    _log('last_requirement_failures', component_id, repo_root)\n"
    "    return []\n"
    "\n"
    "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None,\n"
    "                    *, rerun_on_env_drift=False, rerun=None):\n"
    "    _log('check_readiness', repo_root)\n"
    "    return {'scope': 'whole-corpus', 'ready': True, 'components': {},\n"
    "            'capabilities': {}, 'secret_scan': None, 'not_ready_reasons': [], 'notes': []}\n"
)


VERIFIER_ORCHESTRATOR = (
    "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
    "DEFAULT_TEST_TIMEOUT = 300.0\n"
    "\n"
    "def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):\n"
    "    _log('verify', component_id, repo_root, mutate=mutate)\n"
    "    return _V(component_id)\n"
)


LICENSE_SCANNER = (
    "def scan(component_id, repo_root):\n"
    "    _log('license_scan', component_id, repo_root)\n"
    "    return _L(component_id)\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return 'ls@1'\n"
)


SECRET_SCANNER = (
    "def scan(repo_root):\n"
    "    _log('secret_scan', repo_root)\n"
    "    return _S()\n"
    "\n"
    "def scan_files(paths, repo_root=None):\n"
    "    _log('secret_scan_files', paths, repo_root)\n"
    "    result = _S()\n"
    "    result['scope'] = 'precommit'\n"
    "    return result\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return 'ss@1'\n"
    "\n"
    "def propose(repo_root):\n"
    "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
)


PROVENANCE_WRITER = (
    "def write_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_provenance', component_id, repo_root)\n"
    "    return None\n"
    "\n"
    "def write_sealed_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_sealed_provenance', component_id, repo_root)\n"
    "    return None\n"
    "\n"
    "def code_files(component_id, repo_root):\n"
    "    _log('code_files', component_id, repo_root)\n"
    "    return {}\n"
)


SPEC_REVIEWER = (
    "def open_contradictions(component_id, repo_root):\n"
    "    _log('open_contradictions', component_id, repo_root)\n"
    "    return []\n"
)


def write_stub(repo_root, slug, source, log_path):
    module = slug.replace("-", "_")
    directory = repo_root / "gen" / slug
    directory.mkdir(parents=True, exist_ok=True)
    prelude = PRELUDE.replace("__LOG__", repr(str(log_path)))
    (directory / (module + ".py")).write_text(prelude + source, encoding="utf-8")


def build_repo(tmp_path, drift):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    log_path.write_text("", encoding="utf-8")

    comp_dir = repo_root / "specs" / "components" / "foo"
    (comp_dir / "requirements").mkdir(parents=True)
    (comp_dir / "acceptance").mkdir(parents=True)
    (comp_dir / "component.md").write_text(
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Foo\n",
        encoding="utf-8",
    )
    (comp_dir / "requirements" / "R-FOO-001.md").write_text(
        "# R-FOO-001\n\n**R-FOO-001** — `run` MUST work.\n", encoding="utf-8"
    )
    (comp_dir / "acceptance" / "AC-FOO-001.md").write_text(
        "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: generated-test\n\nGiven x\nWhen y\nThen z\n",
        encoding="utf-8",
    )

    write_stub(repo_root, "provenance-checker", PROVENANCE_CHECKER, log_path)
    write_stub(repo_root, "spec-bundle-assembler", SPEC_BUNDLE_ASSEMBLER, log_path)
    write_stub(repo_root, "generation-loop", generation_loop_source(drift), log_path)
    write_stub(repo_root, "provenance-tracker", PROVENANCE_TRACKER, log_path)
    write_stub(repo_root, "verifier-orchestrator", VERIFIER_ORCHESTRATOR, log_path)
    write_stub(repo_root, "license-scanner", LICENSE_SCANNER, log_path)
    write_stub(repo_root, "secret-scanner", SECRET_SCANNER, log_path)
    write_stub(repo_root, "provenance-writer", PROVENANCE_WRITER, log_path)
    write_stub(repo_root, "spec-reviewer", SPEC_REVIEWER, log_path)
    return repo_root, log_path


def read_calls(log_path):
    return [
        json.loads(line)["call"]
        for line in log_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def run_main(repo_root):
    return component_gate_runner.main(
        ["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root)]
    )


def test_interface_drift_findings_printed_exactly_once(tmp_path, capsys):
    repo_root, log_path = build_repo(tmp_path, drift=True)

    code = run_main(repo_root)
    out = capsys.readouterr().out

    assert "run_attempts" in read_calls(log_path)
    assert code == 1
    lines = out.splitlines()
    expected = "interface drift: " + F
    assert lines.count(expected) == 1, out


def test_no_interface_drift_line_without_findings(tmp_path, capsys):
    repo_root, log_path = build_repo(tmp_path, drift=False)

    code = run_main(repo_root)
    out = capsys.readouterr().out

    assert "run_attempts" in read_calls(log_path)
    assert code == 1
    for line in out.splitlines():
        assert not line.startswith("interface drift:"), out