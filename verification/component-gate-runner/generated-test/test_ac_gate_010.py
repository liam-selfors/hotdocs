# hotdocs-criterion: sha256:b9b0ff5a448808fec11dbcf1c90ecb3867344226bc16e0370eca57be37df5703
import json
from pathlib import Path

import pytest

import component_gate_runner


VALID_TOML = "[generate]\nmax_attempts = 5\nmode = \"agentic\"\n"
TURBO_TOML = "[generate]\nmax_attempts = 5\nmode = \"turbo\"\n"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _header(log_path):
    return (
        "import json\n"
        "import types\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "def _log(fn, **kw):\n"
        "    rec = {'fn': fn}\n"
        "    rec.update(kw)\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(json.dumps(rec, default=repr) + '\\n')\n"
        "\n"
        "VREPORT = {\n"
        "    'component_id': 'comp-foo',\n"
        "    'criteria': [{'id': 'AC-FOO-001', 'covers': 'R-FOO-001', 'kind': 'compiled', 'result': 'pass'}],\n"
        "    'requirement_results': {'R-FOO-001': 'pass'},\n"
        "    'interface_drift': False,\n"
        "    'mutation_score': 0.92,\n"
        "    'mutation_error': None,\n"
        "    'mutation_threshold': 0.8,\n"
        "    'mutation_mutants': 25,\n"
        "    'mutation_killed': 23,\n"
        "    'mutation_survivors': [],\n"
        "    'assets': [],\n"
        "    'drivers': [],\n"
        "    'overall': 'pass',\n"
        "}\n"
        "\n"
    )


def _write(repo_root, slug, source):
    module = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(source)


def _build_repo(tmp_path, toml_text):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    log_path.write_text("")
    h = _header(log_path)

    comp_dir = repo_root / "specs" / "components" / "foo"
    comp_dir.mkdir(parents=True)
    (comp_dir / "component.md").write_text(
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "sealed: true\n"
        "source_path: legacy/foo/\n"
        "---\n"
        "\n"
        "# Foo\n"
    )

    if toml_text is not None:
        (repo_root / "hotdocs.toml").write_text(toml_text)

    _write(repo_root, "provenance-checker", h + (
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key', component_id=component_id)\n"
        "    return None\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key', component_id=component_id)\n"
        "    return types.SimpleNamespace(\n"
        "        spec_bundle_hash='sha256:abc',\n"
        "        spec_bundle_parts={'spec': 'sha256:01', 'dependency_code': 'sha256:02'},\n"
        "        gate_versions={'compiler': 'criterion-compiler@1.0.0', 'generated_test': 'generated_test@1.0.0',\n"
        "                       'verifier': 'verifier-orchestrator@2.0.0', 'license_scanner': 'license_scanner@4.0.0-no-reference-corpus',\n"
        "                       'secret_scanner': 'secret_scanner@0.0.0', 'generator': 'generator@3.0.0+v11'},\n"
        "        assets=[], drivers=[])\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance', component_id=component_id)\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'environment_changes': []}\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance', component_id=component_id)\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None, 'written_at': None}\n"
    ))

    _write(repo_root, "spec-reviewer", h + (
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions', component_id=component_id)\n"
        "    return []\n"
        "\n"
        "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        "    _log('check')\n"
        "    return {'targets': list(targets), 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
        "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
        "\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    def judge(term, local_text, glossary_text):\n"
        "        return None\n"
        "    return judge\n"
        "\n"
        "def main(argv=None):\n"
        "    return 0\n"
    ))

    _write(repo_root, "spec-bundle-assembler", h + (
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble', component_id=component_id, mode=mode)\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:abc', 'spec': '',\n"
        "            'interface': '', 'constraints': '', 'dependency_interfaces': {},\n"
        "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
        "            'hint_code': None,\n"
        "            'spec_bundle_parts': {'spec': 'sha256:01', 'dependency_code': 'sha256:02'}}\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion', component_id=component_id)\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': 'R-FOO-001',\n"
        "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
        "            'dependency_interfaces': {}, 'testing': ''}\n"
    ))

    _write(repo_root, "generation-loop", h + (
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
        "    _log('run_attempts', component_id=component_id, model=model, mode=mode,\n"
        "         max_attempts=max_attempts, max_attempts_type=type(max_attempts).__name__)\n"
        "    generation_result = {\n"
        "        'component_id': component_id, 'spec_bundle_hash': 'sha256:abc', 'model': model,\n"
        "        'prompt_version': 'v12', 'cache_hit': False, 'files': {'foo.py': 'x = 1\\n'},\n"
        "        'model_call_error': None, 'refused': None, 'retry_feedback': retry_feedback,\n"
        "        'mode': mode, 'transcript_sha256': None, 'turns': 1, 'tool_calls': 0, 'isolation': None,\n"
        "    }\n"
        "    return {\n"
        "        'passed': True,\n"
        "        'stop_reason': 'passed',\n"
        "        'attempts': [{'number': 1, 'outcome': 'passed', 'retry_feedback': [],\n"
        "                      'error_category': None, 'surface_ok': True, 'overall': 'pass',\n"
        "                      'failed_requirements': [], 'transcript_sha256': None,\n"
        "                      'reauthored_tests': []}],\n"
        "        'generation_result': generation_result,\n"
        "        'verification_report': dict(VREPORT),\n"
        "        'surface_report': {'ok': True, 'findings': []},\n"
        "    }\n"
        "\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures')\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n"
        "\n"
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
    ))

    _write(repo_root, "provenance-tracker", h + (
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record', component_id=component_id)\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-a1b2c3', 'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': {}, 'verification': None}\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    ))

    _write(repo_root, "verifier-orchestrator", h + (
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify', component_id=component_id)\n"
        "    return dict(VREPORT)\n"
    ))

    _write(repo_root, "license-scanner", h + (
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan', component_id=component_id)\n"
        "    return {'component_id': component_id,\n"
        "            'gate_version': 'license_scanner@4.0.0-no-reference-corpus',\n"
        "            'evaluated': False, 'reason': 'no-reference-corpus',\n"
        "            'similarity_score': None, 'block_threshold': None, 'blocked': False,\n"
        "            'matches': [], 'notified': False, 'notification_delivery_error': None,\n"
        "            'cache_hit': False}\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'license_scanner@4.0.0-no-reference-corpus'\n"
    ))

    _write(repo_root, "secret-scanner", h + (
        "def _result(scope):\n"
        "    return {'scope': scope, 'gate_version': 'secret_scanner@0.0.0', 'flagged': False,\n"
        "            'matches': [], 'allowed': [], 'digests': [], 'unused_allowlist_entries': [],\n"
        "            'notified': False, 'notification_delivery_error': None, 'cache_hit': False}\n"
        "\n"
        "def scan(repo_root):\n"
        "    _log('secret_scan')\n"
        "    return _result('full')\n"
        "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    _log('secret_scan_files')\n"
        "    return _result('precommit')\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'secret_scanner@0.0.0'\n"
        "\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    ))

    _write(repo_root, "provenance-writer", h + (
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance', component_id=component_id)\n"
        "    return None\n"
        "\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance', component_id=component_id)\n"
        "    return None\n"
    ))

    return repo_root, log_path


def _calls(log_path):
    out = []
    for line in log_path.read_text().splitlines():
        if line.strip():
            out.append(json.loads(line))
    return out


def _run_attempts_calls(log_path):
    return [c for c in _calls(log_path) if c["fn"] == "run_attempts"]


def test_file_values_reach_run_attempts(tmp_path, monkeypatch):
    repo_root, log_path = _build_repo(tmp_path, VALID_TOML)
    monkeypatch.chdir(tmp_path)
    component_gate_runner.main(
        ["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root)]
    )
    calls = _run_attempts_calls(log_path)
    assert len(calls) == 1, _calls(log_path)
    assert calls[0]["max_attempts"] == 5
    assert calls[0]["max_attempts_type"] == "int"
    assert calls[0]["mode"] == "agentic"


def test_flags_override_file_values(tmp_path, monkeypatch):
    repo_root, log_path = _build_repo(tmp_path, VALID_TOML)
    monkeypatch.chdir(tmp_path)
    component_gate_runner.main(
        [
            "generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root),
            "--max-attempts=1", "--mode=single",
        ]
    )
    calls = _run_attempts_calls(log_path)
    assert len(calls) == 1, _calls(log_path)
    assert calls[0]["max_attempts"] == 1
    assert calls[0]["max_attempts_type"] == "int"
    assert calls[0]["mode"] == "single"


@pytest.mark.parametrize(
    "toml_text, extra",
    [
        (TURBO_TOML, []),
        (VALID_TOML, ["--max-attempts=0"]),
        (VALID_TOML, ["--mode=turbo"]),
    ],
    ids=["file-mode-turbo", "flag-max-attempts-0", "flag-mode-turbo"],
)
def test_invalid_values_are_usage_errors(tmp_path, monkeypatch, capsys, toml_text, extra):
    repo_root, log_path = _build_repo(tmp_path, toml_text)
    monkeypatch.chdir(tmp_path)
    capsys.readouterr()
    rc = component_gate_runner.main(
        ["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root)] + extra
    )
    err = capsys.readouterr().err
    assert rc == 2
    lines = err.splitlines()
    assert lines, "expected output on stderr"
    assert lines[0].startswith("usage error: "), err
    assert _run_attempts_calls(log_path) == []