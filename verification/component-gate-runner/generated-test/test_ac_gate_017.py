# hotdocs-criterion: sha256:bdeae61be8ca621c834952f5759c942051ba944b54270a20123294a66d988ce1
import json
from pathlib import Path

import component_gate_runner


MESSAGE = (
    "corpus is not lint-clean: specs/components/foo/component.md:3: "
    "R-LINT-024: cites D1"
)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _common(log_path):
    return (
        "import json\n"
        "import os\n"
        "import importlib.util\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "def _log(name, *args, **kwargs):\n"
        "    with open(LOG, 'a') as fh:\n"
        "        fh.write(json.dumps({'call': name, 'args': [repr(a) for a in args], "
        "'kwargs': sorted(kwargs)}) + '\\n')\n"
    )


def _write(repo_root, slug, module, source):
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(source)


def _verification_report():
    return (
        "{'component_id': component_id, 'criteria': [], 'requirement_results': {}, "
        "'interface_drift': False, 'interface_drift_findings': [], "
        "'mutation_score': None, 'mutation_error': None, 'mutation_threshold': None, "
        "'mutation_mutants': None, 'mutation_killed': None, 'mutation_survivors': [], "
        "'assets': [], 'drivers': [], 'overall': 'pass'}"
    )


def _license_result():
    return (
        "{'component_id': component_id, 'gate_version': 'license_scanner@4.0.0-no-reference-corpus', "
        "'evaluated': False, 'reason': 'no-reference-corpus', 'similarity_score': None, "
        "'block_threshold': None, 'blocked': False, 'matches': [], 'notified': False, "
        "'notification_delivery_error': None, 'cache_hit': False}"
    )


def _secret_result():
    return (
        "{'scope': 'full', 'gate_version': 'secret_scanner@4.0.0', 'flagged': False, "
        "'matches': [], 'allowed': [], 'digests': [], 'unused_allowlist_entries': [], "
        "'notified': False, 'notification_delivery_error': None, 'cache_hit': False}"
    )


def _build_repo(repo_root, log_path):
    comp_dir = repo_root / "specs" / "components" / "foo"
    comp_dir.mkdir(parents=True, exist_ok=True)
    (comp_dir / "component.md").write_text(
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Foo\n"
    )

    common = _common(log_path)

    _write(repo_root, "spec-bundle-assembler", "spec_bundle_assembler", common + (
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble', component_id, repo_root, mode=mode)\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:00', "
        "'spec': '', 'interface': '', 'constraints': '', 'dependency_interfaces': {}, "
        "'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '', "
        "'hint_code': None, 'spec_bundle_parts': {'spec': 'sha256:00', 'dependency_code': 'sha256:00'}}\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion', component_id, criterion_id, repo_root)\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '', "
        "'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '', "
        "'dependency_interfaces': {}, 'testing': ''}\n"
    ))

    _write(repo_root, "provenance-checker", "provenance_checker", common + (
        "MESSAGE = " + repr(MESSAGE) + "\n"
        "def _precondition_failure_class(repo_root):\n"
        "    path = os.path.join(str(repo_root), 'gen', 'spec-bundle-assembler', 'spec_bundle_assembler.py')\n"
        "    spec = importlib.util.spec_from_file_location('fake_sba_for_provenance_checker', path)\n"
        "    mod = importlib.util.module_from_spec(spec)\n"
        "    spec.loader.exec_module(mod)\n"
        "    return mod.PreconditionFailure\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key', component_id, repo_root)\n"
        "    return None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key', component_id, repo_root)\n"
        "    raise _precondition_failure_class(repo_root)(MESSAGE)\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance', component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts)\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None, "
        "'license_scan': None, 'secret_scan': None, 'environment_changes': []}\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance', component_id, repo_root)\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', "
        "'verification_report': None, 'license_scan': None, 'secret_scan': None, "
        "'owners': None, 'source_hash': None, 'written_at': None}\n"
    ))

    _write(repo_root, "generation-loop", "generation_loop", common + (
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response', "
        "'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file', 'missing_asset', 'malformed_layout')\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3, "
        "retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False, on_attempt=None):\n"
        "    _log('run_attempts', component_id, repo_root, model)\n"
        "    return {'passed': False, 'stop_reason': 'max_attempts', 'attempts': [], "
        "'generation_result': None, 'verification_report': None, 'surface_report': None}\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures', model, seed, repo_root)\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n"
    ))

    _write(repo_root, "provenance-tracker", "provenance_tracker", common + (
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record', component_id, spec_bundle_hash, repo_root)\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-000000', 'component_id': component_id, "
        "'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash, "
        "'generation': {}, 'verification': None}\n"
    ))

    _write(repo_root, "verifier-orchestrator", "verifier_orchestrator", common + (
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify', component_id, repo_root)\n"
        "    return " + _verification_report() + "\n"
    ))

    _write(repo_root, "license-scanner", "license_scanner", common + (
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan', component_id, repo_root)\n"
        "    return " + _license_result() + "\n"
        "def gate_version(repo_root):\n"
        "    return 'license_scanner@4.0.0-no-reference-corpus'\n"
    ))

    _write(repo_root, "secret-scanner", "secret_scanner", common + (
        "def scan(repo_root):\n"
        "    _log('secret_scan', repo_root)\n"
        "    return " + _secret_result() + "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    _log('secret_scan_files', paths, repo_root)\n"
        "    return " + _secret_result() + "\n"
        "def gate_version(repo_root):\n"
        "    return 'secret_scanner@4.0.0'\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    ))

    _write(repo_root, "provenance-writer", "provenance_writer", common + (
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance', component_id, repo_root)\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance', component_id, repo_root)\n"
        "    return None\n"
    ))

    _write(repo_root, "spec-reviewer", "spec_reviewer", common + (
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions', component_id, repo_root)\n"
        "    return []\n"
    ))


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
        ["generate", "comp-foo", "--model=m", "--repo-root", str(repo_root)]
    )
    captured = capsys.readouterr()

    assert code == 1

    err = captured.err
    lines = err.splitlines()
    assert len(lines) == 1, err
    assert err.rstrip("\n") == "generate: comp-foo: " + MESSAGE
    assert "Traceback" not in err

    calls = _calls(log_path)
    assert "current_provenance_key" in calls
    assert "run_attempts" not in calls