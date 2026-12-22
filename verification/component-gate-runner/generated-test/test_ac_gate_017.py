# hotdocs-criterion: sha256:87e39f6aa51841cec8d68dc2739f17e4a2bc05e6a9b1a29e4982f0ec3f0977b4
import json
from pathlib import Path

import component_gate_runner


MESSAGE = "corpus is not lint-clean: specs/components/foo/component.md:3: R-LINT-024: cites D1"


def _common(log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "def _log(name, *args, **kwargs):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(json.dumps({'call': name, 'args': [repr(a) for a in args], "
        "'kwargs': {k: repr(v) for k, v in kwargs.items()}}) + '\\n')\n"
    )


def _write(repo_root, slug, source):
    module_name = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    path = d / (module_name + ".py")
    path.write_text(source)
    return path


def _verification_report_src():
    return (
        "def _report(component_id):\n"
        "    return {'component_id': component_id, 'criteria': [], 'requirement_results': {},\n"
        "            'interface_drift': False, 'interface_drift_findings': [],\n"
        "            'mutation_score': None, 'mutation_error': None, 'mutation_threshold': None,\n"
        "            'mutation_mutants': None, 'mutation_killed': None, 'mutation_survivors': [],\n"
        "            'assets': [], 'drivers': [], 'overall': 'pass'}\n"
    )


def _license_src():
    return (
        "def _license(component_id):\n"
        "    return {'component_id': component_id, 'gate_version': 'license_scanner@4.0.0-no-reference-corpus',\n"
        "            'evaluated': False, 'reason': 'no-reference-corpus', 'similarity_score': None,\n"
        "            'block_threshold': None, 'blocked': False, 'matches': [], 'notified': False,\n"
        "            'notification_delivery_error': None, 'cache_hit': False}\n"
    )


def _secret_src():
    return (
        "def _secret():\n"
        "    return {'scope': 'full', 'gate_version': 'secret_scanner@4.0.0+detect-secrets.1.5.0',\n"
        "            'flagged': False, 'matches': [], 'allowed': [], 'digests': [],\n"
        "            'unused_allowlist_entries': [], 'notified': False,\n"
        "            'notification_delivery_error': None, 'cache_hit': False}\n"
    )


def _build_repo(repo_root, log_path):
    common = _common(log_path)

    comp_dir = repo_root / "specs" / "components" / "foo"
    comp_dir.mkdir(parents=True, exist_ok=True)
    (comp_dir / "component.md").write_text(
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "sealed: true\n"
        "source_path: legacy/foo/\n"
        "---\n"
        "\n"
        "# Foo\n"
    )

    assembler_path = _write(
        repo_root,
        "spec-bundle-assembler",
        common
        + "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble', component_id, repo_root=repo_root, mode=mode)\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:00',\n"
        "            'spec': '', 'interface': '', 'constraints': '', 'dependency_interfaces': {},\n"
        "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
        "            'hint_code': None, 'spec_bundle_parts': {'spec': 'sha256:00', 'dependency_code': 'sha256:00'}}\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion', component_id, criterion_id, repo_root)\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',\n"
        "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
        "            'dependency_interfaces': {}, 'testing': ''}\n",
    )

    _write(
        repo_root,
        "provenance-checker",
        common
        + "import importlib.util\n"
        "ASSEMBLER_PATH = " + repr(str(assembler_path)) + "\n"
        "MESSAGE = " + repr(MESSAGE) + "\n"
        "def _precondition_failure_class():\n"
        "    spec = importlib.util.spec_from_file_location('ac_gate_017_assembler_for_exc', ASSEMBLER_PATH)\n"
        "    mod = importlib.util.module_from_spec(spec)\n"
        "    spec.loader.exec_module(mod)\n"
        "    return mod.PreconditionFailure\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key', component_id, repo_root)\n"
        "    return None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key', component_id, repo_root)\n"
        "    raise _precondition_failure_class()(MESSAGE)\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance', component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts)\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'environment_changes': []}\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance', component_id, repo_root)\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None,\n"
        "            'source_hash': None, 'written_at': None}\n",
    )

    _write(
        repo_root,
        "generation-loop",
        common
        + "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
        "    _log('run_attempts', component_id, bundle, repo_root, model, mode=mode)\n"
        "    return {'passed': False, 'stop_reason': 'max_attempts', 'attempts': [],\n"
        "            'generation_result': None, 'verification_report': None, 'surface_report': None}\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures', model, seed, repo_root, llm_backend)\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n",
    )

    _write(
        repo_root,
        "provenance-tracker",
        common
        + "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record', component_id, spec_bundle_hash, repo_root)\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-000000', 'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': {}, 'verification': None}\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
        "                    rerun_on_env_drift=False, rerun=None):\n"
        "    _log('check_readiness', repo_root)\n"
        "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
        "            'secret_scan': None, 'not_ready_reasons': []}\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    _log('last_requirement_failures', component_id, repo_root)\n"
        "    return []\n",
    )

    _write(
        repo_root,
        "verifier-orchestrator",
        common
        + _verification_report_src()
        + "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify', component_id, repo_root)\n"
        "    return _report(component_id)\n",
    )

    _write(
        repo_root,
        "license-scanner",
        common
        + _license_src()
        + "def scan(component_id, repo_root):\n"
        "    _log('license_scan', component_id, repo_root)\n"
        "    return _license(component_id)\n"
        "def gate_version(repo_root):\n"
        "    _log('license_gate_version', repo_root)\n"
        "    return 'license_scanner@4.0.0-no-reference-corpus'\n",
    )

    _write(
        repo_root,
        "secret-scanner",
        common
        + _secret_src()
        + "def scan(repo_root):\n"
        "    _log('secret_scan', repo_root)\n"
        "    return _secret()\n"
        "def scan_files(paths, repo_root=None):\n"
        "    _log('secret_scan_files', paths, repo_root)\n"
        "    r = _secret()\n"
        "    r['scope'] = 'precommit'\n"
        "    return r\n"
        "def gate_version(repo_root):\n"
        "    _log('secret_gate_version', repo_root)\n"
        "    return 'secret_scanner@4.0.0+detect-secrets.1.5.0'\n"
        "def propose(repo_root):\n"
        "    _log('propose', repo_root)\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n",
    )

    _write(
        repo_root,
        "provenance-writer",
        common
        + "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance', component_id, repo_root)\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance', component_id, repo_root)\n"
        "    return None\n",
    )

    _write(
        repo_root,
        "spec-reviewer",
        common
        + "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        "    _log('check', targets, repo_root)\n"
        "    return {'targets': list(targets), 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
        "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    _log('glossary_judge', model)\n"
        "    def judge(term, local_text, glossary_text):\n"
        "        return None\n"
        "    return judge\n"
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions', component_id, repo_root)\n"
        "    return []\n"
        "def main(argv=None):\n"
        "    return 0\n",
    )


def _calls(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line)["call"] for line in log_path.read_text().splitlines() if line.strip()]


def test_ac_gate_017_unbuildable_bundle_ends_generate_with_one_line(tmp_path, capsys):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _build_repo(repo_root, log_path)

    code = component_gate_runner.main(
        ["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root)]
    )

    captured = capsys.readouterr()
    assert code == 1
    expected = "generate: comp-foo: " + MESSAGE
    lines = captured.err.splitlines()
    assert lines == [expected], captured.err
    assert "Traceback" not in captured.err

    calls = _calls(log_path)
    assert "current_provenance_key" in calls
    assert "run_attempts" not in calls