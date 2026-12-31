# hotdocs-criterion: sha256:3b14ea3c367d33c9b4f7d0d3bfb385268c82fa5cfc159913df41449b0b808e31
import json
from pathlib import Path

import component_gate_runner


MESSAGE = (
    "corpus is not lint-clean: specs/components/foo/component.md:3: "
    "R-LINT-024: cites D1"
)


def _logger_source(log_path):
    return (
        "import json as _json\n"
        "_LOG = " + repr(str(log_path)) + "\n"
        "def _log(name, *args, **kwargs):\n"
        "    with open(_LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(_json.dumps({'call': name, 'args': [repr(a) for a in args],"
        " 'kwargs': {k: repr(v) for k, v in kwargs.items()}}) + '\\n')\n"
    )


V_SRC = (
    "def _v(component_id):\n"
    "    return {'component_id': component_id, 'criteria': [], 'requirement_results': {},\n"
    "            'interface_drift': False, 'interface_drift_findings': [],\n"
    "            'mutation_score': 1.0, 'mutation_error': None, 'mutation_threshold': 0.8,\n"
    "            'mutation_mutants': 10, 'mutation_killed': 10, 'mutation_survivors': [],\n"
    "            'assets': [], 'drivers': [], 'containment': 'contained by the caller',\n"
    "            'overall': 'pass'}\n"
    "def _l(component_id):\n"
    "    return {'component_id': component_id, 'gate_version': 'ls@1', 'evaluated': False,\n"
    "            'reason': 'no-reference-corpus', 'similarity_score': None,\n"
    "            'block_threshold': None, 'blocked': False, 'matches': [], 'notified': False,\n"
    "            'notification_delivery_error': None, 'cache_hit': False}\n"
    "def _s():\n"
    "    return {'scope': 'full', 'gate_version': 'ss@1', 'flagged': False, 'matches': [],\n"
    "            'allowed': [], 'digests': [], 'unused_allowlist_entries': [],\n"
    "            'notified': False, 'notification_delivery_error': None, 'cache_hit': False}\n"
)


def _write(repo_root, slug, body, log_path):
    module = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(_logger_source(log_path) + V_SRC + body, encoding="utf-8")


def _setup(repo_root, log_path):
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
        "# Foo\n",
        encoding="utf-8",
    )

    _write(repo_root, "provenance-checker", (
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key', component_id, repo_root)\n"
        "    return None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key', component_id, repo_root)\n"
        "    raise PreconditionFailure(" + repr(MESSAGE) + ")\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root,"
        " spec_bundle_parts=None):\n"
        "    _log('check_provenance', component_id)\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'environment_changes': [],\n"
        "            'environment_error': None, 'code_changes': [], 'notes': []}\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance', component_id)\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed',\n"
        "            'verification_report': None, 'license_scan': None, 'secret_scan': None,\n"
        "            'owners': None, 'source_hash': None, 'written_at': None}\n"
    ), log_path)

    _write(repo_root, "spec-bundle-assembler", (
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble', component_id)\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:h'}\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion', component_id)\n"
        "    return {}\n"
        "def criterion_headers(component_id, repo_root):\n"
        "    _log('criterion_headers', component_id)\n"
        "    return {}\n"
    ), log_path)

    _write(repo_root, "generation-loop", (
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single',"
        " max_attempts=3, retry_feedback=None, seed=0, llm_backend=None,"
        " allow_unisolated_exec=False, on_attempt=None):\n"
        "    _log('run_attempts', component_id)\n"
        "    return {'passed': True, 'stop_reason': 'passed',\n"
        "            'attempts': [{'number': 1, 'outcome': 'passed', 'retry_feedback': [],\n"
        "                          'error_category': None, 'surface_ok': True, 'overall': 'pass',\n"
        "                          'failed_requirements': [], 'transcript_sha256': None,\n"
        "                          'reauthored_tests': []}],\n"
        "            'generation_result': {'component_id': component_id,\n"
        "                'spec_bundle_hash': 'sha256:h', 'model': 'm', 'prompt_version': 'v1',\n"
        "                'cache_hit': False, 'files': {'foo.py': 'x = 1\\n'},\n"
        "                'model_call_error': None, 'refused': None, 'retry_feedback': None,\n"
        "                'mode': 'single', 'transcript_sha256': None, 'turns': 1,\n"
        "                'tool_calls': 0, 'isolation': None},\n"
        "            'verification_report': _v(component_id),\n"
        "            'surface_report': {'ok': True, 'findings': []}}\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures', model)\n"
        "    return (lambda b: {'model_call_error': None, 'file': None},"
        " lambda b: {'result': 'pass'})\n"
    ), log_path)

    _write(repo_root, "provenance-tracker", (
        "def write_attempt_record(component_id, generation_result, verification_report,"
        " spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record', component_id)\n"
        "    return {}\n"
    ), log_path)

    _write(repo_root, "verifier-orchestrator", (
        "GATE_VERSION = 'v@1'\n"
        "def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):\n"
        "    _log('verify', component_id)\n"
        "    return _v(component_id)\n"
    ), log_path)

    _write(repo_root, "license-scanner", (
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan', component_id)\n"
        "    return _l(component_id)\n"
        "def gate_version(repo_root):\n"
        "    return 'ls@1'\n"
    ), log_path)

    _write(repo_root, "secret-scanner", (
        "def scan(repo_root):\n"
        "    _log('secret_scan')\n"
        "    return _s()\n"
        "def gate_version(repo_root):\n"
        "    return 'ss@1'\n"
    ), log_path)

    _write(repo_root, "provenance-writer", (
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance', component_id)\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance', component_id)\n"
        "def code_files(component_id, repo_root):\n"
        "    return {}\n"
    ), log_path)

    _write(repo_root, "spec-reviewer", (
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions', component_id)\n"
        "    return []\n"
    ), log_path)


def _calls(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line)["call"]
            for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_ac_gate_017_precondition_failure_ends_generate_with_one_line(tmp_path, capsys, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _setup(repo_root, log_path)
    monkeypatch.chdir(repo_root)

    capsys.readouterr()
    code = component_gate_runner.main(
        ["generate", "comp-foo", "--model=m", "--repo-root", str(repo_root)]
    )
    captured = capsys.readouterr()

    assert code == 1
    assert captured.err.splitlines() == ["generate: comp-foo: " + MESSAGE]
    assert "Traceback" not in captured.err

    calls = _calls(log_path)
    assert "current_provenance_key" in calls
    assert "run_attempts" not in calls