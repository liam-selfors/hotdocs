# hotdocs-criterion: sha256:47793ad68b681b4abddae51ee7e2b89820d21fe6f11a00d578ce80069776fb8a
import json
from pathlib import Path

import pytest

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _prelude(log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "def _log(fn, **kw):\n"
        "    rec = {'fn': fn}\n"
        "    rec.update(kw)\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(json.dumps(rec, default=str) + '\\n')\n"
        "\n"
        "VREPORT = {\n"
        "    'component_id': 'comp-foo',\n"
        "    'criteria': [],\n"
        "    'requirement_results': {},\n"
        "    'interface_drift': False,\n"
        "    'interface_drift_findings': [],\n"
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
    )


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def _write_fakes(repo_root, log_path):
    gen = repo_root / "gen"
    pre = _prelude(log_path)

    _write(
        gen / "provenance-checker" / "provenance_checker.py",
        pre
        + "class _Key(dict):\n"
        "    def __getattr__(self, name):\n"
        "        try:\n"
        "            return self[name]\n"
        "        except KeyError:\n"
        "            raise AttributeError(name)\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key', component_id=component_id)\n"
        "    return None\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key', component_id=component_id)\n"
        "    return _Key(\n"
        "        spec_bundle_hash='sha256:abc',\n"
        "        spec_bundle_parts={'spec': 'sha256:01', 'dependency_code': 'sha256:02'},\n"
        "        gate_versions={\n"
        "            'compiler': 'criterion-compiler@1.0.0',\n"
        "            'generated_test': 'generated_test@1.0.0',\n"
        "            'verifier': 'verifier-orchestrator@2.0.0',\n"
        "            'license_scanner': 'license_scanner@4.0.0-no-reference-corpus',\n"
        "            'secret_scanner': 'secret_scanner@0.0.0',\n"
        "            'generator': 'generator@3.0.0+v11',\n"
        "        },\n"
        "        assets=[],\n"
        "        drivers=[],\n"
        "    )\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance', component_id=component_id)\n"
        "    return {\n"
        "        'hit': False,\n"
        "        'reason': 'no manifest',\n"
        "        'verification_report': None,\n"
        "        'license_scan': None,\n"
        "        'secret_scan': None,\n"
        "        'environment_changes': [],\n"
        "        'environment_error': None,\n"
        "        'code_changes': [],\n"
        "    }\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance', component_id=component_id)\n"
        "    return {\n"
        "        'hit': False, 'sealed': False, 'reason': 'not_sealed',\n"
        "        'verification_report': None, 'license_scan': None, 'secret_scan': None,\n"
        "        'owners': None, 'source_hash': None, 'written_at': None,\n"
        "    }\n",
    )

    _write(
        gen / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        pre
        + "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble', component_id=component_id, mode=mode)\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'spec_bundle_hash': 'sha256:abc',\n"
        "        'spec': '', 'interface': '', 'constraints': '',\n"
        "        'dependency_interfaces': {}, 'dependency_context': {},\n"
        "        'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
        "        'hint_code': None,\n"
        "        'spec_bundle_parts': {'spec': 'sha256:01', 'dependency_code': 'sha256:02'},\n"
        "    }\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion', component_id=component_id)\n"
        "    return {\n"
        "        'component_id': component_id, 'criterion_id': criterion_id,\n"
        "        'covers': '', 'criterion_text': '', 'requirement_text': '',\n"
        "        'interface': '', 'glossary': '', 'dependency_interfaces': {}, 'testing': '',\n"
        "    }\n",
    )

    _write(
        gen / "generation-loop" / "generation_loop.py",
        pre
        + "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None,\n"
        "                 allow_unisolated_exec=False, on_attempt=None):\n"
        "    _log('run_attempts', component_id=component_id, model=model, mode=mode,\n"
        "         max_attempts=max_attempts)\n"
        "    gen_result = {\n"
        "        'component_id': component_id, 'spec_bundle_hash': 'sha256:abc',\n"
        "        'model': model, 'prompt_version': 'v1', 'cache_hit': False,\n"
        "        'files': {'foo.py': 'X = 1\\n'}, 'model_call_error': None, 'refused': None,\n"
        "        'retry_feedback': None, 'mode': mode, 'transcript_sha256': None,\n"
        "        'turns': 1, 'tool_calls': 0, 'isolation': None,\n"
        "    }\n"
        "    return {\n"
        "        'passed': True,\n"
        "        'stop_reason': 'passed',\n"
        "        'attempts': [{\n"
        "            'number': 1, 'outcome': 'passed', 'retry_feedback': [],\n"
        "            'error_category': None, 'surface_ok': True, 'overall': 'pass',\n"
        "            'failed_requirements': [], 'transcript_sha256': None,\n"
        "            'reauthored_tests': [],\n"
        "        }],\n"
        "        'generation_result': gen_result,\n"
        "        'verification_report': dict(VREPORT),\n"
        "        'surface_report': {'ok': True, 'findings': []},\n"
        "    }\n"
        "\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures', model=model)\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n",
    )

    _write(
        gen / "provenance-tracker" / "provenance_tracker.py",
        pre
        + "def write_attempt_record(component_id, generation_result, verification_report,\n"
        "                         spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record', component_id=component_id)\n"
        "    return {\n"
        "        'attempt_id': '2026-10-25T14:32:01Z-a1b2c3', 'component_id': component_id,\n"
        "        'timestamp': '2026-10-25T14:32:01Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "        'generation': {}, 'verification': None,\n"
        "    }\n",
    )

    _write(
        gen / "verifier-orchestrator" / "verifier_orchestrator.py",
        pre
        + "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify', component_id=component_id)\n"
        "    return dict(VREPORT)\n",
    )

    _write(
        gen / "license-scanner" / "license_scanner.py",
        pre
        + "def scan(component_id, repo_root):\n"
        "    _log('license_scan', component_id=component_id)\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'gate_version': 'license_scanner@4.0.0-no-reference-corpus',\n"
        "        'evaluated': False, 'reason': 'no-reference-corpus',\n"
        "        'similarity_score': None, 'block_threshold': None, 'blocked': False,\n"
        "        'matches': [], 'notified': False, 'notification_delivery_error': None,\n"
        "        'cache_hit': False,\n"
        "    }\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'license_scanner@4.0.0-no-reference-corpus'\n",
    )

    _write(
        gen / "secret-scanner" / "secret_scanner.py",
        pre
        + "def scan(repo_root):\n"
        "    _log('secret_scan')\n"
        "    return {\n"
        "        'scope': 'full', 'gate_version': 'secret_scanner@0.0.0',\n"
        "        'flagged': False, 'matches': [], 'allowed': [], 'digests': [],\n"
        "        'unused_allowlist_entries': [], 'notified': False,\n"
        "        'notification_delivery_error': None, 'cache_hit': False,\n"
        "    }\n"
        "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    return scan(repo_root)\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'secret_scanner@0.0.0'\n",
    )

    _write(
        gen / "provenance-writer" / "provenance_writer.py",
        pre
        + "class InvalidSealedInputError(Exception):\n"
        "    pass\n"
        "\n"
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance', component_id=component_id)\n"
        "    return None\n"
        "\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance', component_id=component_id)\n"
        "    return None\n"
        "\n"
        "def code_files(component_id, repo_root):\n"
        "    _log('code_files', component_id=component_id)\n"
        "    return {}\n",
    )

    _write(
        gen / "spec-reviewer" / "spec_reviewer.py",
        pre
        + "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions', component_id=component_id)\n"
        "    return []\n",
    )


def _make_repo(tmp_path, toml_text=None):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _write_fakes(repo_root, log_path)
    _write(
        repo_root / "specs" / "components" / "foo" / "component.md",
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
        "# Foo\n",
    )
    if toml_text is not None:
        (repo_root / "hotdocs.toml").write_text(toml_text)
    return repo_root, log_path


def _calls(log_path, fn):
    if not log_path.exists():
        return []
    out = []
    for line in log_path.read_text().splitlines():
        if not line.strip():
            continue
        rec = json.loads(line)
        if rec.get("fn") == fn:
            out.append(rec)
    return out


VALID_TOML = "[generate]\nmax_attempts = 5\nmode = \"agentic\"\n"


def test_file_values_reach_run_attempts(tmp_path):
    repo_root, log_path = _make_repo(tmp_path, VALID_TOML)
    component_gate_runner.main(
        ["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root)]
    )
    calls = _calls(log_path, "run_attempts")
    assert len(calls) == 1
    assert calls[0]["max_attempts"] == 5
    assert calls[0]["mode"] == "agentic"


def test_flags_override_file_values(tmp_path):
    repo_root, log_path = _make_repo(tmp_path, VALID_TOML)
    component_gate_runner.main(
        [
            "generate",
            "comp-foo",
            "--model=m",
            "--repo-root=" + str(repo_root),
            "--max-attempts=1",
            "--mode=single",
        ]
    )
    calls = _calls(log_path, "run_attempts")
    assert len(calls) == 1
    assert calls[0]["max_attempts"] == 1
    assert calls[0]["mode"] == "single"


@pytest.mark.parametrize(
    "toml_text, extra",
    [
        ("[generate]\nmax_attempts = 5\nmode = \"turbo\"\n", []),
        (None, ["--max-attempts=0"]),
        (None, ["--mode=turbo"]),
    ],
    ids=["file-mode-turbo", "flag-max-attempts-0", "flag-mode-turbo"],
)
def test_invalid_value_is_usage_error(tmp_path, capsys, toml_text, extra):
    repo_root, log_path = _make_repo(tmp_path, toml_text)
    capsys.readouterr()
    rc = component_gate_runner.main(
        ["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root)] + extra
    )
    captured = capsys.readouterr()
    assert rc == 2
    lines = captured.err.splitlines()
    assert lines, "expected output on stderr"
    assert lines[0].startswith("usage error: ")
    assert _calls(log_path, "run_attempts") == []