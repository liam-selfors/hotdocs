# hotdocs-criterion: sha256:529cb1a5a60236ef4482348722c8d8bc63da8405f370734a0003d24a0a76299f
"""AC-GATE-002a: on a provenance miss, run_component_gates calls
spec-bundle-assembler's cold-mode assemble, then generation-loop's
run_attempts once with that bundle and its own parameters."""

import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


BUNDLE = {
    "component_id": "comp-foo",
    "spec_bundle_hash": "sha256:h",
    "spec": "SPEC-MARKER-AC-GATE-002a",
    "interface": "INTERFACE-MARKER",
    "constraints": "",
    "dependency_interfaces": {},
    "dependency_context": {},
    "dependency_usage": {},
    "vars": {},
    "glossary": "",
    "hint_code": None,
    "spec_bundle_parts": {"spec": "sha256:s", "dependency_code": "sha256:d"},
    "indirect_code": {},
    "testing_hash": "sha256:e",
}


def _header(log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "def _log(name, **kw):\n"
        "    entry = {'call': name}\n"
        "    entry.update(kw)\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps(entry, default=repr) + '\\n')\n"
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


def _write(repo_root, slug, source):
    module = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(source, encoding="utf-8")


def _make_stand_ins(repo_root, log_path):
    h = _header(log_path)

    _write(repo_root, "provenance-checker", h + (
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key', component_id=component_id)\n"
        "    return None\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key', component_id=component_id)\n"
        "    return {'spec_bundle_hash': 'sha256:h',\n"
        "            'spec_bundle_parts': {'spec': 'sha256:s', 'dependency_code': 'sha256:d'},\n"
        "            'gate_versions': {'verifier': 'v@1'}, 'assets': [], 'drivers': [],\n"
        "            'indirect_code': {}, 'testing_hash': 'sha256:e'}\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance', component_id=component_id)\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'environment_changes': [],\n"
        "            'environment_error': None, 'code_changes': [], 'notes': []}\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance', component_id=component_id)\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed',\n"
        "            'verification_report': None, 'license_scan': None, 'secret_scan': None,\n"
        "            'owners': None, 'source_hash': None, 'written_at': None}\n"
    ))

    _write(repo_root, "spec-bundle-assembler", h + (
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "BUNDLE = " + repr(BUNDLE) + "\n"
        "\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble', component_id=component_id, repo_root=repr(repo_root), mode=mode)\n"
        "    return dict(BUNDLE)\n"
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
    ))

    _write(repo_root, "generation-loop", h + (
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None,\n"
        "                 allow_unisolated_exec=False, on_attempt=None):\n"
        "    _log('run_attempts', component_id=component_id, bundle=bundle,\n"
        "         repo_root=repr(repo_root), model=model, mode=mode, max_attempts=max_attempts,\n"
        "         retry_feedback=retry_feedback, seed=seed, llm_backend_id=id(llm_backend),\n"
        "         allow_unisolated_exec=allow_unisolated_exec,\n"
        "         on_attempt_callable=callable(on_attempt))\n"
        "    gen = {'component_id': component_id, 'spec_bundle_hash': 'sha256:h', 'model': 'm',\n"
        "           'prompt_version': 'v1', 'cache_hit': False, 'files': {'foo.py': 'x = 1\\n'},\n"
        "           'model_call_error': None, 'refused': None, 'retry_feedback': None,\n"
        "           'mode': 'single', 'transcript_sha256': None, 'turns': 1, 'tool_calls': 0,\n"
        "           'isolation': None}\n"
        "    return {'passed': True, 'stop_reason': 'passed',\n"
        "            'attempts': [{'number': 1, 'outcome': 'passed', 'retry_feedback': [],\n"
        "                          'error_category': None, 'surface_ok': True, 'overall': 'pass',\n"
        "                          'failed_requirements': [], 'transcript_sha256': None,\n"
        "                          'reauthored_tests': []}],\n"
        "            'generation_result': gen, 'verification_report': _V(component_id),\n"
        "            'surface_report': {'ok': True, 'findings': []}}\n"
        "\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures', model=model, seed=seed)\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n"
    ))

    _write(repo_root, "provenance-tracker", h + (
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record', component_id=component_id)\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-aaaaaa', 'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': {}, 'verification': None}\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
        "                    rerun_on_env_drift=False, rerun=None):\n"
        "    _log('check_readiness')\n"
        "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
        "            'secret_scan': None, 'not_ready_reasons': [], 'notes': []}\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    _log('last_requirement_failures', component_id=component_id)\n"
        "    return []\n"
    ))

    _write(repo_root, "verifier-orchestrator", h + (
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):\n"
        "    _log('verify', component_id=component_id, mutate=mutate)\n"
        "    return _V(component_id)\n"
    ))

    _write(repo_root, "license-scanner", h + (
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan', component_id=component_id)\n"
        "    return _L(component_id)\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'ls@1'\n"
    ))

    _write(repo_root, "secret-scanner", h + (
        "def scan(repo_root):\n"
        "    _log('secret_scan')\n"
        "    return _S()\n"
        "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    _log('secret_scan_files')\n"
        "    r = _S()\n"
        "    r['scope'] = 'precommit'\n"
        "    return r\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'ss@1'\n"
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
        "\n"
        "def code_files(component_id, repo_root):\n"
        "    return {}\n"
    ))

    _write(repo_root, "spec-reviewer", h + (
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions', component_id=component_id)\n"
        "    return []\n"
        "\n"
        "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        "    _log('check')\n"
        "    return {'targets': list(targets), 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
        "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [],\n"
        "            'degraded': False}\n"
        "\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    def judge(term, local_text, glossary_text):\n"
        "        return None\n"
        "    return judge\n"
        "\n"
        "def main(argv=None):\n"
        "    return 0\n"
    ))


class _SentinelBackend:
    def __repr__(self):
        return "<sentinel-backend-ac-gate-002a>"


def _read_log(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_ac_gate_002a_miss_calls_assemble_then_run_attempts(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_dir = tmp_path / "logs"
    log_dir.mkdir()
    log_path = log_dir / "calls.jsonl"

    comp_dir = repo_root / "specs" / "components" / "foo"
    comp_dir.mkdir(parents=True)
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

    _make_stand_ins(repo_root, log_path)

    sentinel = _SentinelBackend()
    component_gate_runner.run_component_gates(
        "comp-foo", repo_root, "m", seed=3,
        llm_backend=sentinel, retry_feedback=["R-FOO-002"],
        max_attempts=2, mode="agentic", allow_unisolated_exec=True,
    )

    entries = _read_log(log_path)
    names = [e["call"] for e in entries]

    assert names.count("assemble") == 1, names
    assert names.count("run_attempts") == 1, names
    assert names.index("assemble") < names.index("run_attempts"), names
    assert "make_closures" not in names, names

    assemble_entry = entries[names.index("assemble")]
    assert assemble_entry["component_id"] == "comp-foo"
    assert assemble_entry["mode"] == "cold"
    assert assemble_entry["repo_root"] == repr(repo_root)

    ra = entries[names.index("run_attempts")]
    assert ra["component_id"] == "comp-foo"
    assert ra["bundle"] == BUNDLE
    assert ra["repo_root"] == repr(repo_root)
    assert ra["model"] == "m"
    assert ra["mode"] == "agentic"
    assert ra["max_attempts"] == 2 and type(ra["max_attempts"]) is int
    assert ra["retry_feedback"] == ["R-FOO-002"]
    assert ra["seed"] == 3 and type(ra["seed"]) is int
    assert ra["llm_backend_id"] == id(sentinel)
    assert ra["allow_unisolated_exec"] is True
    assert ra["on_attempt_callable"] is True