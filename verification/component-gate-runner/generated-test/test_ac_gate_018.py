# hotdocs-criterion: sha256:3069e97dc0e4978e372db50c1b589b807d15dd90d222bb1500e91aea75cca333
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


VR_PASS = {
    "component_id": "comp-foo",
    "criteria": [
        {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"}
    ],
    "requirement_results": {"R-FOO-001": "pass"},
    "interface_drift": False,
    "interface_drift_findings": [],
    "mutation_score": 0.92,
    "mutation_error": None,
    "mutation_threshold": 0.8,
    "mutation_mutants": 25,
    "mutation_killed": 23,
    "mutation_survivors": [],
    "assets": [],
    "drivers": [],
    "overall": "pass",
}


def license_result(blocked):
    return {
        "component_id": "comp-foo",
        "gate_version": "license_scanner@4.0.0-no-reference-corpus",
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


def secret_result(flagged):
    matches = []
    if flagged:
        matches = [{"rule_id": "AWS Access Key", "risk_tier": "high",
                    "file": "gen/foo/foo.py", "line": 1}]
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


GEN_RESULT = {
    "component_id": "comp-foo",
    "spec_bundle_hash": "sha256:abc",
    "model": "m",
    "prompt_version": "v1",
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

ATTEMPT = {
    "number": 1,
    "outcome": "passed",
    "retry_feedback": [],
    "error_category": None,
    "surface_ok": True,
    "overall": "pass",
    "failed_requirements": [],
    "transcript_sha256": None,
    "reauthored_tests": [],
}

LOOP_PASSED = {
    "passed": True,
    "stop_reason": "passed",
    "attempts": [ATTEMPT],
    "generation_result": GEN_RESULT,
    "verification_report": VR_PASS,
    "surface_report": {"ok": True, "findings": []},
}


def log_header(log):
    return (
        "LOG = " + repr(str(log)) + "\n"
        "def _log(name):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(name + '\\n')\n"
        "\n"
    )


def write_module(repo_root, slug, source):
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (slug.replace("-", "_") + ".py")).write_text(source)


def build_repo(repo_root, log, check_result, loop_result, contradictions,
               license_blocked, secret_flagged):
    comp_dir = repo_root / "specs" / "components" / "foo"
    comp_dir.mkdir(parents=True, exist_ok=True)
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
    header = log_header(log)

    write_module(repo_root, "provenance-checker", header + (
        "CHECK = " + repr(check_result) + "\n"
        "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:abc'\n"
        "        self.spec_bundle_parts = {'spec': 'sha256:1', 'dependency_code': 'sha256:2'}\n"
        "        self.gate_versions = {'compiler': 'c@1', 'generated_test': 'g@1',\n"
        "            'verifier': 'v@1', 'license_scanner': 'l@1',\n"
        "            'secret_scanner': 's@1', 'generator': 'gen@1+v1'}\n"
        "        self.assets = [{'kind': 'python', 'path': '.', 'definition_sha256': None,\n"
        "            'adapter_sha256': 'sha256:0', 'versions': {'python': '3'},\n"
        "            'lockfile_sha256': None}]\n"
        "        self.drivers = []\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key')\n"
        "    return None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key')\n"
        "    return _Key()\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance')\n"
        "    return dict(CHECK)\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance')\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed',\n"
        "        'verification_report': None, 'license_scan': None, 'secret_scan': None,\n"
        "        'owners': None, 'source_hash': None, 'written_at': None}\n"
    ))

    write_module(repo_root, "spec-bundle-assembler", header + (
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble')\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:abc',\n"
        "        'spec': '', 'interface': '', 'constraints': '',\n"
        "        'dependency_interfaces': {}, 'dependency_context': {},\n"
        "        'dependency_usage': {}, 'vars': {}, 'glossary': '', 'hint_code': None,\n"
        "        'spec_bundle_parts': {'spec': 'sha256:1', 'dependency_code': 'sha256:2'}}\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion')\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id,\n"
        "        'covers': '', 'criterion_text': '', 'requirement_text': '',\n"
        "        'interface': '', 'glossary': '', 'dependency_interfaces': {}, 'testing': ''}\n"
    ))

    write_module(repo_root, "generation-loop", header + (
        "LOOP = " + repr(loop_result) + "\n"
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "    'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "    'missing_asset', 'malformed_layout')\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single',\n"
        "        max_attempts=3, retry_feedback=None, seed=0, llm_backend=None,\n"
        "        allow_unisolated_exec=False, on_attempt=None):\n"
        "    _log('run_attempts')\n"
        "    return dict(LOOP)\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures')\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n"
    ))

    write_module(repo_root, "provenance-tracker", header + (
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record')\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-a', 'component_id': component_id,\n"
        "        'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "        'generation': {}, 'verification': None}\n"
    ))

    write_module(repo_root, "verifier-orchestrator", header + (
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "VR = " + repr(VR_PASS) + "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify')\n"
        "    return dict(VR)\n"
    ))

    write_module(repo_root, "license-scanner", header + (
        "RESULT = " + repr(license_result(license_blocked)) + "\n"
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan')\n"
        "    return dict(RESULT)\n"
        "def gate_version(repo_root):\n"
        "    return RESULT['gate_version']\n"
    ))

    write_module(repo_root, "secret-scanner", header + (
        "RESULT = " + repr(secret_result(secret_flagged)) + "\n"
        "def scan(repo_root):\n"
        "    _log('secret_scan')\n"
        "    return dict(RESULT)\n"
        "def scan_files(paths, repo_root=None):\n"
        "    _log('secret_scan_files')\n"
        "    return dict(RESULT)\n"
        "def gate_version(repo_root):\n"
        "    return RESULT['gate_version']\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    ))

    write_module(repo_root, "provenance-writer", header + (
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance')\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance')\n"
        "    return None\n"
    ))

    write_module(repo_root, "spec-reviewer", header + (
        "CONTRADICTIONS = " + repr(contradictions) + "\n"
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions')\n"
        "    return [dict(c) for c in CONTRADICTIONS]\n"
    ))


MISS_NO_MANIFEST = {
    "hit": False,
    "reason": "no manifest",
    "verification_report": None,
    "license_scan": None,
    "secret_scan": None,
    "environment_changes": [],
}


def run_main(repo_root, capsys, extra=None):
    argv = ["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root)]
    if extra:
        argv = argv + extra
    capsys.readouterr()
    code = component_gate_runner.main(argv)
    out = capsys.readouterr().out
    return code, out


def test_passing_miss_text_layout(tmp_path, capsys):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    build_repo(repo_root, log, MISS_NO_MANIFEST, LOOP_PASSED, [], False, False)

    code, out = run_main(repo_root, capsys)

    assert code == 0
    lines = out.splitlines()
    assert lines[:4] == [
        "comp-foo: passed",
        "attempt 1: passed",
        "license_scan blocked: false",
        "secret_scan flagged: false",
    ]
    assert "run_attempts" in log.read_text().splitlines()


def test_provenance_hit_text_layout(tmp_path, capsys):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    hit = {
        "hit": True,
        "reason": None,
        "verification_report": VR_PASS,
        "license_scan": license_result(False),
        "secret_scan": secret_result(True),
        "environment_changes": [],
    }
    build_repo(repo_root, log, hit, LOOP_PASSED, [], False, False)

    code, out = run_main(repo_root, capsys)

    assert code == 0
    lines = out.splitlines()
    assert lines[:3] == [
        "comp-foo: provenance hit",
        "license_scan blocked: false",
        "secret_scan flagged: true",
    ]
    calls = log.read_text().splitlines() if log.exists() else []
    assert "run_attempts" not in calls


def test_spec_contradiction_text_layout(tmp_path, capsys):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    build_repo(
        repo_root, log, MISS_NO_MANIFEST, LOOP_PASSED,
        [{"criterion_id": "AC-FOO-001", "missing": "two vs three"}],
        False, False,
    )

    code, out = run_main(repo_root, capsys)

    assert code == 1
    lines = out.splitlines()
    assert lines[:3] == [
        "comp-foo: spec_contradiction",
        "license_scan blocked: null",
        "secret_scan flagged: null",
    ]
    assert "open_contradictions" in log.read_text().splitlines()


def test_json_format_is_one_line(tmp_path, capsys):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    build_repo(repo_root, log, MISS_NO_MANIFEST, LOOP_PASSED, [], False, False)

    code, out = run_main(repo_root, capsys, ["--format=json"])

    assert code == 0
    lines = out.splitlines()
    assert len(lines) == 1
    assert out.rstrip("\n") == lines[0]
    parsed = json.loads(lines[0])
    assert isinstance(parsed, dict)
    assert field(parsed, "component_id") == "comp-foo"