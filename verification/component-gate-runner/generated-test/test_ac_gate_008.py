# hotdocs-criterion: sha256:f40d13dfebff3e447be85eeebb9a2b2fb0baf99211507e85a91ed1adbd553b36
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


G1 = {
    "component_id": "comp-foo",
    "spec_bundle_hash": "sha256:k",
    "model": "m-test",
    "prompt_version": "g1-prompt",
    "cache_hit": False,
    "files": {},
    "model_call_error": {"category": "truncated_response", "message": "cut off g1"},
    "refused": None,
    "retry_feedback": None,
    "mode": "single",
    "transcript_sha256": None,
    "turns": 1,
    "tool_calls": 0,
    "isolation": None,
}

G2 = {
    "component_id": "comp-foo",
    "spec_bundle_hash": "sha256:k",
    "model": "m-test",
    "prompt_version": "g2-prompt",
    "cache_hit": False,
    "files": {"foo.py": "def foo():\n    return 2\n"},
    "model_call_error": None,
    "refused": None,
    "retry_feedback": None,
    "mode": "single",
    "transcript_sha256": None,
    "turns": 1,
    "tool_calls": 0,
    "isolation": None,
}

R2 = {
    "component_id": "comp-foo",
    "criteria": [
        {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"},
    ],
    "requirement_results": {"R-FOO-001": "pass"},
    "interface_drift": False,
    "interface_drift_findings": [],
    "mutation_score": 0.95,
    "mutation_error": None,
    "mutation_threshold": 0.8,
    "mutation_mutants": 20,
    "mutation_killed": 19,
    "mutation_survivors": ["foo.py:2: 2 -> 3"],
    "assets": [],
    "drivers": [],
    "overall": "pass",
}

ATTEMPTS = [
    {"number": 1, "outcome": "generation_failed", "retry_feedback": [],
     "error_category": "truncated_response", "surface_ok": None, "overall": None,
     "failed_requirements": [], "transcript_sha256": None, "reauthored_tests": []},
    {"number": 2, "outcome": "passed", "retry_feedback": [],
     "error_category": None, "surface_ok": True, "overall": "pass",
     "failed_requirements": [], "transcript_sha256": None, "reauthored_tests": []},
]

LICENSE = {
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

SECRET = {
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


def _header(log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "def _log(fn, **kw):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(json.dumps({'fn': fn, 'args': kw}, default=repr) + '\\n')\n"
        "\n"
    )


def _write(repo_root, slug, source):
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (slug.replace("-", "_") + ".py")).write_text(source)


def _setup(repo_root, log_path, tracker_raises):
    h = _header(log_path)

    # specs for the component (criteria and generated-test dir reads)
    comp_dir = repo_root / "specs" / "components" / "foo"
    (comp_dir / "acceptance").mkdir(parents=True, exist_ok=True)
    (comp_dir / "component.md").write_text(
        "---\nid: comp-foo\ntitle: Foo\nstatus: draft\nowners: [team-a]\n---\n\n# Foo\n"
    )
    (comp_dir / "acceptance" / "AC-FOO-001.md").write_text(
        "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: compiled\n"
    )

    gate_versions = {
        "compiler": "criterion-compiler@1.0.0",
        "generated_test": "generated_test@1.0.0",
        "verifier": "verifier-orchestrator@5.0.0",
        "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
        "secret_scanner": "secret_scanner@4.0.0+detect-secrets.1.5.0",
        "generator": "generator@3.0.0+v11",
    }
    assets = [{"kind": "python", "path": ".", "definition_sha256": None,
               "adapter_sha256": "sha256:a", "versions": {"python": "3.12.4"},
               "lockfile_sha256": None}]

    checker = (
        h
        + "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:k'\n"
        "        self.spec_bundle_parts = {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}\n"
        "        self.gate_versions = " + repr(gate_versions) + "\n"
        "        self.assets = " + repr(assets) + "\n"
        "        self.drivers = []\n"
        "\n"
        "class _SealedKey:\n"
        "    def __init__(self):\n"
        "        self.owners = ['team-a']\n"
        "        self.source_path = 'legacy/foo/'\n"
        "        self.source_hash = 'sha256:' + '0' * 64\n"
        "        self.verifier_version = 'verifier-orchestrator@5.0.0'\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key', component_id=component_id, repo_root=str(repo_root))\n"
        "    return None\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key', component_id=component_id, repo_root=str(repo_root))\n"
        "    return _Key()\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance', component_id=component_id, spec_bundle_hash=spec_bundle_hash)\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'environment_changes': [],\n"
        "            'environment_error': None, 'code_changes': []}\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance', component_id=component_id)\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None,\n"
        "            'source_hash': None, 'written_at': None}\n"
    )
    _write(repo_root, "provenance-checker", checker)

    reviewer = (
        h
        + "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions', component_id=component_id)\n"
        "    return []\n"
        "\n"
        "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        "    _log('check')\n"
        "    return {'targets': targets, 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
        "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
        "\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    def judge(term, local_text, glossary_text):\n"
        "        return None\n"
        "    return judge\n"
        "\n"
        "def main(argv=None):\n"
        "    return 0\n"
    )
    _write(repo_root, "spec-reviewer", reviewer)

    assembler = (
        h
        + "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble', component_id=component_id, mode=mode)\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:k', 'spec': '',\n"
        "            'interface': '', 'constraints': '', 'dependency_interfaces': {},\n"
        "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
        "            'hint_code': None,\n"
        "            'spec_bundle_parts': {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}}\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion', component_id=component_id, criterion_id=criterion_id)\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',\n"
        "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
        "            'dependency_interfaces': {}, 'testing': ''}\n"
    )
    _write(repo_root, "spec-bundle-assembler", assembler)

    loop = (
        h
        + "G1 = " + repr(G1) + "\n"
        "G2 = " + repr(G2) + "\n"
        "R2 = " + repr(R2) + "\n"
        "ATTEMPTS = " + repr(ATTEMPTS) + "\n"
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
        "    _log('run_attempts', component_id=component_id, model=model)\n"
        "    if on_attempt is not None:\n"
        "        on_attempt(ATTEMPTS[0], G1, None)\n"
        "        on_attempt(ATTEMPTS[1], G2, R2)\n"
        "    return {'passed': True, 'stop_reason': 'passed', 'attempts': ATTEMPTS,\n"
        "            'generation_result': G2, 'verification_report': R2,\n"
        "            'surface_report': {'ok': True, 'findings': []}}\n"
        "\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures', model=model)\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': ''}\n"
        "    return (test_author, judge)\n"
    )
    _write(repo_root, "generation-loop", loop)

    if tracker_raises:
        tail = "    raise RuntimeError('attempt record write failed')\n"
    else:
        tail = (
            "    return {'attempt_id': '2026-01-01T00:00:00Z-abc123', 'component_id': component_id,\n"
            "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
            "            'generation': json.loads(json.dumps(generation_result, default=repr)),\n"
            "            'verification': json.loads(json.dumps(verification_report, default=repr))}\n"
        )
    tracker = (
        h
        + "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record', component_id=component_id,\n"
        "         generation_result=generation_result, verification_report=verification_report,\n"
        "         spec_bundle_hash=spec_bundle_hash, repo_root=str(repo_root))\n"
        + tail
        + "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None,\n"
        "                    *, rerun_on_env_drift=False, rerun=None):\n"
        "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
        "            'secret_scan': None, 'not_ready_reasons': []}\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    )
    _write(repo_root, "provenance-tracker", tracker)

    verifier = (
        h
        + "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "R2 = " + repr(R2) + "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify', component_id=component_id)\n"
        "    return dict(R2)\n"
    )
    _write(repo_root, "verifier-orchestrator", verifier)

    license_src = (
        h
        + "LICENSE = " + repr(LICENSE) + "\n"
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan', component_id=component_id)\n"
        "    return dict(LICENSE)\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return LICENSE['gate_version']\n"
    )
    _write(repo_root, "license-scanner", license_src)

    secret_src = (
        h
        + "SECRET = " + repr(SECRET) + "\n"
        "def scan(repo_root):\n"
        "    _log('secret_scan')\n"
        "    return dict(SECRET)\n"
        "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    r = dict(SECRET)\n"
        "    r['scope'] = 'precommit'\n"
        "    return r\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return SECRET['gate_version']\n"
        "\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    )
    _write(repo_root, "secret-scanner", secret_src)

    writer = (
        h
        + "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance', component_id=component_id)\n"
        "    return None\n"
        "\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance', component_id=component_id)\n"
        "    return None\n"
        "\n"
        "def code_files(component_id, repo_root):\n"
        "    return {}\n"
    )
    _write(repo_root, "provenance-writer", writer)


def _read_log(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text().splitlines() if line.strip()]


def test_on_attempt_writes_one_record_per_attempt(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _setup(repo_root, log_path, tracker_raises=False)

    component_gate_runner.run_component_gates("comp-foo", repo_root, "m-test")

    calls = [c for c in _read_log(log_path) if c["fn"] == "write_attempt_record"]
    assert len(calls) == 2, calls

    first = calls[0]["args"]
    assert first["component_id"] == "comp-foo"
    assert first["generation_result"] == G1
    assert first["verification_report"] is None
    assert first["spec_bundle_hash"] == "sha256:k"
    assert first["repo_root"] == str(repo_root)

    second = calls[1]["args"]
    assert second["component_id"] == "comp-foo"
    assert second["generation_result"] == G2
    assert second["verification_report"] == R2
    assert second["spec_bundle_hash"] == "sha256:k"
    assert second["repo_root"] == str(repo_root)


def test_write_attempt_record_error_does_not_change_result(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _setup(repo_root, log_path, tracker_raises=True)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m-test")

    calls = [c for c in _read_log(log_path) if c["fn"] == "write_attempt_record"]
    assert len(calls) >= 1
    assert field(result, "blocked") is False