# hotdocs-criterion: sha256:4747b46f77a47a42acaa741d12c3c993f8275f5bf82d157f96c982ce6fa624dd
import json
from pathlib import Path

import component_gate_runner


F = "run(a) is documented, but gen/foo/foo.py defines run(a, repo_root)"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _header(log_path):
    return (
        "import json\n"
        "import types\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "def _log(name):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(json.dumps({'call': name}) + '\\n')\n"
    )


def _write(repo_root, slug, source):
    module = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(source, encoding="utf-8")


def _license_scan():
    return {
        "component_id": "comp-foo",
        "gate_version": "license_scanner@4.0.0-no-reference-corpus",
        "evaluated": False,
        "reason": "no-reference-corpus",
        "similarity_score": None,
        "block_threshold": None,
        "blocked": False,
        "matches": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def _secret_scan():
    return {
        "scope": "full",
        "gate_version": "secret_scanner@4.0.0+detect-secrets.1.5.0",
        "flagged": False,
        "matches": [],
        "allowed": [],
        "digests": [],
        "unused_allowlist_entries": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def _report(with_drift):
    report = {
        "component_id": "comp-foo",
        "criteria": [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "generated-test", "result": "pass"}
        ],
        "requirement_results": {"R-FOO-001": "pass"},
        "interface_drift": bool(with_drift),
        "mutation_score": 1.0,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 4,
        "mutation_killed": 4,
        "mutation_survivors": [],
        "assets": [],
        "drivers": [],
        "overall": "fail",
    }
    if with_drift:
        report["interface_drift_findings"] = [F]
    return report


def _build_repo(repo_root, with_drift):
    log = repo_root / "calls.log"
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

    h = _header(log)

    _write(
        repo_root,
        "provenance-checker",
        h
        + "def _hash():\n"
        "    return 'sha256:' + 'a' * 64\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key')\n"
        "    return None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key')\n"
        "    return types.SimpleNamespace(\n"
        "        spec_bundle_hash=_hash(),\n"
        "        spec_bundle_parts={'spec': _hash(), 'dependency_code': _hash()},\n"
        "        gate_versions={'compiler': 'criterion-compiler@1.0.0',\n"
        "                       'generated_test': 'generated_test@1.0.0',\n"
        "                       'verifier': 'verifier-orchestrator@5.0.0',\n"
        "                       'license_scanner': 'license_scanner@4.0.0-no-reference-corpus',\n"
        "                       'secret_scanner': 'secret_scanner@4.0.0',\n"
        "                       'generator': 'generator@3.0.0+v11'},\n"
        "        assets=[], drivers=[])\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance')\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'environment_changes': [],\n"
        "            'environment_error': None, 'code_changes': []}\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance')\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None,\n"
        "            'source_hash': None, 'written_at': None}\n",
    )

    _write(
        repo_root,
        "spec-reviewer",
        h
        + "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions')\n"
        "    return []\n",
    )

    _write(
        repo_root,
        "spec-bundle-assembler",
        h
        + "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble')\n"
        "    h = 'sha256:' + 'a' * 64\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': h, 'spec': '',\n"
        "            'interface': '', 'constraints': '', 'dependency_interfaces': {},\n"
        "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {},\n"
        "            'glossary': '', 'hint_code': None,\n"
        "            'spec_bundle_parts': {'spec': h, 'dependency_code': h}}\n",
    )

    _write(
        repo_root,
        "generation-loop",
        h
        + "REPORT = " + repr(_report(with_drift)) + "\n"
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
        "    _log('run_attempts')\n"
        "    return {'passed': False, 'stop_reason': 'max_attempts',\n"
        "            'attempts': [{'number': 1, 'outcome': 'verification_failed', 'retry_feedback': [],\n"
        "                          'error_category': None, 'surface_ok': True, 'overall': 'fail',\n"
        "                          'failed_requirements': [], 'transcript_sha256': None,\n"
        "                          'reauthored_tests': []}],\n"
        "            'generation_result': {'files': {'foo.py': 'x = 1\\n'}, 'model_call_error': None},\n"
        "            'verification_report': REPORT,\n"
        "            'surface_report': None}\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures')\n"
        "    return (lambda bundle: {'model_call_error': None, 'file': None},\n"
        "            lambda bundle: {'result': 'pass', 'rationale': None})\n",
    )

    _write(
        repo_root,
        "provenance-tracker",
        h
        + "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record')\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-000000', 'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': {}, 'verification': None}\n",
    )

    _write(
        repo_root,
        "verifier-orchestrator",
        h
        + "REPORT = " + repr(_report(with_drift)) + "\n"
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify')\n"
        "    return REPORT\n",
    )

    _write(
        repo_root,
        "license-scanner",
        h
        + "RESULT = " + repr(_license_scan()) + "\n"
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan')\n"
        "    return RESULT\n"
        "def gate_version(repo_root):\n"
        "    return RESULT['gate_version']\n",
    )

    _write(
        repo_root,
        "secret-scanner",
        h
        + "RESULT = " + repr(_secret_scan()) + "\n"
        "def scan(repo_root):\n"
        "    _log('secret_scan')\n"
        "    return RESULT\n"
        "def scan_files(paths, repo_root=None):\n"
        "    return RESULT\n"
        "def gate_version(repo_root):\n"
        "    return RESULT['gate_version']\n",
    )

    _write(
        repo_root,
        "provenance-writer",
        h
        + "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance')\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance')\n"
        "    return None\n"
        "def code_files(component_id, repo_root):\n"
        "    return {}\n",
    )
    return log


def _calls(log):
    if not log.exists():
        return []
    return [json.loads(line)["call"] for line in log.read_text().splitlines() if line.strip()]


def _run(repo_root, capsys):
    code = component_gate_runner.main(
        ["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root)]
    )
    out = capsys.readouterr().out
    return code, out


def test_interface_drift_finding_printed_once(tmp_path, capsys):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = _build_repo(repo_root, with_drift=True)

    code, out = _run(repo_root, capsys)

    assert "run_attempts" in _calls(log)
    assert code == 1
    lines = out.splitlines()
    assert lines.count("interface drift: " + F) == 1


def test_no_interface_drift_line_without_findings(tmp_path, capsys):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = _build_repo(repo_root, with_drift=False)

    code, out = _run(repo_root, capsys)

    assert "run_attempts" in _calls(log)
    assert code == 1
    for line in out.splitlines():
        assert not line.startswith("interface drift:")