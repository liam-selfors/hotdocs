# hotdocs-criterion: sha256:bcc9f2225c677b4da524c6a3a069cfe6184741b61026914b981a809015a8a346
import json
from pathlib import Path

import component_gate_runner


HASH = "sha256:" + "0" * 64


def _gate_versions():
    return {
        "compiler": "criterion-compiler@1.0.0",
        "generated_test": "generated_test@1.0.0",
        "verifier": "verifier-orchestrator@5.0.0",
        "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
        "secret_scanner": "secret_scanner@4.0.0+detect-secrets.1.5.0",
        "generator": "generator@3.0.0+v11",
    }


def _verification_report(overall="pass"):
    return {
        "component_id": "comp-foo",
        "criteria": [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"},
        ],
        "requirement_results": {"R-FOO-001": "pass"},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": 0.9,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 10,
        "mutation_killed": 9,
        "mutation_survivors": ["foo.py:1: a < b -> a >= b"],
        "assets": [],
        "drivers": [],
        "overall": overall,
    }


def _license_scan(blocked=False):
    return {
        "component_id": "comp-foo",
        "gate_version": "license_scanner@4.0.3+9f2c41ab07de",
        "evaluated": True,
        "reason": None,
        "similarity_score": 0.1,
        "block_threshold": 0.7,
        "blocked": blocked,
        "matches": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def _secret_scan(flagged=False):
    matches = []
    if flagged:
        matches = [{"rule_id": "Secret Keyword", "risk_tier": "high", "file": "gen/foo/foo.py", "line": 1}]
    return {
        "scope": "full",
        "gate_version": "secret_scanner@4.0.0+detect-secrets.1.5.0",
        "flagged": flagged,
        "matches": matches,
        "allowed": [],
        "digests": [],
        "unused_allowlist_entries": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def _generation_result():
    return {
        "component_id": "comp-foo",
        "spec_bundle_hash": HASH,
        "model": "m",
        "prompt_version": "v12",
        "cache_hit": False,
        "files": {"foo.py": "X = 1\n"},
        "model_call_error": None,
        "refused": None,
        "retry_feedback": None,
        "mode": "single",
        "transcript_sha256": None,
        "turns": 1,
        "tool_calls": 0,
        "isolation": None,
    }


def _loop_result():
    return {
        "passed": True,
        "stop_reason": "passed",
        "attempts": [
            {"number": 1, "outcome": "passed", "retry_feedback": [],
             "error_category": None, "surface_ok": True, "overall": "pass",
             "failed_requirements": [], "transcript_sha256": None,
             "reauthored_tests": []},
        ],
        "generation_result": _generation_result(),
        "verification_report": _verification_report("pass"),
        "surface_report": {"ok": True, "findings": []},
    }


def _miss():
    return {
        "hit": False,
        "reason": "no manifest",
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
        "environment_changes": [],
    }


def _hit_secret_flagged():
    return {
        "hit": True,
        "reason": None,
        "verification_report": _verification_report("pass"),
        "license_scan": _license_scan(blocked=False),
        "secret_scan": _secret_scan(flagged=True),
        "environment_changes": [],
    }


def _common(log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "def _log(name, *args, **kwargs):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(name + ' ' + repr(args) + ' ' + repr(sorted(kwargs)) + '\\n')\n"
    )


def _write_fake(repo_root, slug, source):
    module = slug.replace("-", "_")
    d = Path(repo_root) / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(source, encoding="utf-8")


def _build(repo_root, check_result, contradictions, log_path):
    repo_root = Path(repo_root)
    comp_dir = repo_root / "specs" / "components" / "foo"
    comp_dir.mkdir(parents=True, exist_ok=True)
    (comp_dir / "component.md").write_text(
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [team-a]\n"
        "---\n"
        "\n"
        "# Foo\n",
        encoding="utf-8",
    )
    common = _common(log_path)

    _write_fake(repo_root, "provenance-checker", common + (
        "HASH = " + repr(HASH) + "\n"
        "GATE_VERSIONS = " + repr(_gate_versions()) + "\n"
        "CHECK_RESULT = " + repr(check_result) + "\n"
        "class ProvenanceKey:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = HASH\n"
        "        self.spec_bundle_parts = {'spec': HASH, 'dependency_code': HASH}\n"
        "        self.gate_versions = dict(GATE_VERSIONS)\n"
        "        self.assets = [{'kind': 'python', 'path': '.', 'definition_sha256': None,\n"
        "                        'adapter_sha256': HASH, 'versions': {'python': '3.12.4'},\n"
        "                        'lockfile_sha256': None}]\n"
        "        self.drivers = []\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key', component_id)\n"
        "    return None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key', component_id)\n"
        "    return ProvenanceKey()\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance', component_id)\n"
        "    return json.loads(json.dumps(CHECK_RESULT))\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance', component_id)\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed',\n"
        "            'verification_report': None, 'license_scan': None, 'secret_scan': None,\n"
        "            'owners': None, 'source_hash': None, 'written_at': None}\n"
    ))

    _write_fake(repo_root, "spec-bundle-assembler", common + (
        "HASH = " + repr(HASH) + "\n"
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble', component_id, mode=mode)\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': HASH, 'spec': '',\n"
        "            'interface': '', 'constraints': '', 'dependency_interfaces': {},\n"
        "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {},\n"
        "            'glossary': '', 'hint_code': None,\n"
        "            'spec_bundle_parts': {'spec': HASH, 'dependency_code': HASH}}\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion', component_id, criterion_id)\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',\n"
        "            'criterion_text': '', 'requirement_text': '', 'interface': '',\n"
        "            'glossary': '', 'dependency_interfaces': {}, 'testing': ''}\n"
    ))

    _write_fake(repo_root, "generation-loop", common + (
        "LOOP_RESULT = " + repr(_loop_result()) + "\n"
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures', model, seed)\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': ''}\n"
        "    return (test_author, judge)\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None,\n"
        "                 allow_unisolated_exec=False, on_attempt=None):\n"
        "    _log('run_attempts', component_id, model, mode=mode)\n"
        "    return json.loads(json.dumps(LOOP_RESULT))\n"
    ))

    _write_fake(repo_root, "provenance-tracker", common + (
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record', component_id)\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-000000', 'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': {}, 'verification': None}\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    _log('last_requirement_failures', component_id)\n"
        "    return []\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None,\n"
        "                    *, rerun_on_env_drift=False, rerun=None):\n"
        "    _log('check_readiness')\n"
        "    return {'scope': 'whole-corpus', 'ready': True, 'components': {},\n"
        "            'capabilities': {}, 'secret_scan': None, 'not_ready_reasons': []}\n"
    ))

    _write_fake(repo_root, "verifier-orchestrator", common + (
        "REPORT = " + repr(_verification_report("pass")) + "\n"
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify', component_id)\n"
        "    return json.loads(json.dumps(REPORT))\n"
    ))

    _write_fake(repo_root, "license-scanner", common + (
        "RESULT = " + repr(_license_scan(blocked=False)) + "\n"
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan', component_id)\n"
        "    return json.loads(json.dumps(RESULT))\n"
        "def gate_version(repo_root):\n"
        "    return RESULT['gate_version']\n"
    ))

    _write_fake(repo_root, "secret-scanner", common + (
        "RESULT = " + repr(_secret_scan(flagged=False)) + "\n"
        "class AllowlistInvalidError(Exception):\n"
        "    pass\n"
        "def scan(repo_root):\n"
        "    _log('secret_scan')\n"
        "    return json.loads(json.dumps(RESULT))\n"
        "def scan_files(paths, repo_root=None):\n"
        "    _log('scan_files')\n"
        "    r = json.loads(json.dumps(RESULT))\n"
        "    r['scope'] = 'precommit'\n"
        "    return r\n"
        "def gate_version(repo_root):\n"
        "    return RESULT['gate_version']\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    ))

    _write_fake(repo_root, "provenance-writer", common + (
        "class MissingInputError(Exception):\n"
        "    pass\n"
        "class InvalidSealedInputError(Exception):\n"
        "    pass\n"
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance', component_id)\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance', component_id)\n"
        "    return None\n"
    ))

    _write_fake(repo_root, "spec-reviewer", common + (
        "CONTRADICTIONS = " + repr(contradictions) + "\n"
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions', component_id)\n"
        "    return json.loads(json.dumps(CONTRADICTIONS))\n"
        "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        "    _log('check')\n"
        "    return {'targets': list(targets), 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
        "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [],\n"
        "            'degraded': False}\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    def judge(term, local_text, glossary_text):\n"
        "        return None\n"
        "    return judge\n"
        "def main(argv=None):\n"
        "    return 0\n"
    ))
    return repo_root


def _run(repo_root, capsys, monkeypatch, extra=None):
    monkeypatch.chdir(repo_root)
    argv = ["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root)]
    if extra:
        argv = argv + list(extra)
    capsys.readouterr()
    code = component_gate_runner.main(argv)
    out = capsys.readouterr().out
    return code, out


def test_text_layout_passing_attempt(tmp_path, capsys, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build(repo_root, _miss(), [], tmp_path / "calls.log")
    code, out = _run(repo_root, capsys, monkeypatch)
    assert code == 0
    lines = out.splitlines()
    assert lines[:4] == [
        "comp-foo: passed",
        "attempt 1: passed",
        "license_scan blocked: false",
        "secret_scan flagged: false",
    ]


def test_text_layout_provenance_hit(tmp_path, capsys, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build(repo_root, _hit_secret_flagged(), [], tmp_path / "calls.log")
    code, out = _run(repo_root, capsys, monkeypatch)
    assert code == 0
    lines = out.splitlines()
    assert lines[:3] == [
        "comp-foo: provenance hit",
        "license_scan blocked: false",
        "secret_scan flagged: true",
    ]


def test_text_layout_spec_contradiction(tmp_path, capsys, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    contradictions = [{"criterion_id": "AC-FOO-001", "missing": "two vs three"}]
    _build(repo_root, _miss(), contradictions, tmp_path / "calls.log")
    code, out = _run(repo_root, capsys, monkeypatch)
    assert code == 1
    lines = out.splitlines()
    assert lines[:3] == [
        "comp-foo: spec_contradiction",
        "license_scan blocked: null",
        "secret_scan flagged: null",
    ]


def test_json_format_is_one_line(tmp_path, capsys, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build(repo_root, _miss(), [], tmp_path / "calls.log")
    code, out = _run(repo_root, capsys, monkeypatch, extra=["--format=json"])
    assert code == 0
    lines = out.splitlines()
    assert len(lines) == 1
    assert out.rstrip("\n") == lines[0]
    json.loads(lines[0])