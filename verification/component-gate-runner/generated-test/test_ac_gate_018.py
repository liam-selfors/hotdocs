# hotdocs-criterion: sha256:bba1cc4b955ac895e5f812d7ab27165f24775e523aa91242cbcbe809f77952d3
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


VERIFICATION_REPORT = {
    "component_id": "comp-foo",
    "criteria": [
        {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"},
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


def license_scan(blocked):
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


def secret_scan(flagged):
    matches = []
    if flagged:
        matches = [{"rule_id": "AWS Access Key", "risk_tier": "high",
                    "file": "gen/foo/config.py", "line": 12}]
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


GENERATION_RESULT = {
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


LOOP_RESULT = {
    "passed": True,
    "stop_reason": "passed",
    "attempts": [{"number": 1, "outcome": "passed"}],
    "generation_result": GENERATION_RESULT,
    "verification_report": VERIFICATION_REPORT,
    "surface_report": {"ok": True, "findings": []},
}


def miss_result(reason="no manifest"):
    return {
        "hit": False,
        "reason": reason,
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
        "notes": [],
    }


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def build_repo(tmp_path, check_result, contradictions, loop_result):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    log_r = repr(str(log))

    write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A fake component.\n",
    )

    logger = (
        "def _log(line):\n"
        "    with open(" + log_r + ", 'a') as fh:\n"
        "        fh.write(line + '\\n')\n"
        "\n"
    )

    write(
        repo_root / "gen" / "provenance-checker" / "provenance_checker.py",
        logger
        + "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:abc'\n"
        "        self.spec_bundle_parts = {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}\n"
        "        self.gate_versions = {'compiler': 'c@1', 'generated_test': 'g@1', 'verifier': 'v@1',\n"
        "                              'license_scanner': 'l@1', 'secret_scanner': 's@1', 'generator': 'gen@1+v1'}\n"
        "        self.assets = [{'kind': 'python', 'path': '.', 'definition_sha256': None,\n"
        "                        'adapter_sha256': 'sha256:a', 'versions': {'python': '3.12'},\n"
        "                        'lockfile_sha256': None}]\n"
        "        self.drivers = []\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key')\n"
        "    return None\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key')\n"
        "    return _Key()\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance')\n"
        "    return " + repr(check_result) + "\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance')\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None,\n"
        "            'written_at': None}\n",
    )

    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        logger
        + "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble')\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:abc', 'spec': '',\n"
        "            'interface': '', 'constraints': '', 'dependency_interfaces': {},\n"
        "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
        "            'hint_code': None,\n"
        "            'spec_bundle_parts': {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}}\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion')\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',\n"
        "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
        "            'dependency_interfaces': {}, 'testing': '', 'fixtures': {}}\n",
    )

    write(
        repo_root / "gen" / "generation-loop" / "generation_loop.py",
        logger
        + "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
        "    _log('run_attempts')\n"
        "    return " + repr(loop_result) + "\n"
        "\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures')\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': ''}\n"
        "    return (test_author, judge)\n",
    )

    write(
        repo_root / "gen" / "provenance-tracker" / "provenance_tracker.py",
        logger
        + "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record')\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-aaaaaa', 'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': {}, 'verification': None}\n",
    )

    write(
        repo_root / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py",
        logger
        + "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify')\n"
        "    return " + repr(VERIFICATION_REPORT) + "\n",
    )

    write(
        repo_root / "gen" / "license-scanner" / "license_scanner.py",
        logger
        + "def scan(component_id, repo_root):\n"
        "    _log('license_scan')\n"
        "    return " + repr(license_scan(False)) + "\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'license_scanner@4.0.3+9f2c41ab07de'\n",
    )

    write(
        repo_root / "gen" / "secret-scanner" / "secret_scanner.py",
        logger
        + "def scan(repo_root):\n"
        "    _log('secret_scan')\n"
        "    return " + repr(secret_scan(False)) + "\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'secret_scanner@4.0.0+detect-secrets.1.5.0'\n",
    )

    write(
        repo_root / "gen" / "provenance-writer" / "provenance_writer.py",
        logger
        + "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance')\n"
        "    return None\n"
        "\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance')\n"
        "    return None\n"
        "\n"
        "def code_files(component_id, repo_root):\n"
        "    return {}\n",
    )

    write(
        repo_root / "gen" / "spec-reviewer" / "spec_reviewer.py",
        logger
        + "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions')\n"
        "    return " + repr(contradictions) + "\n",
    )

    return repo_root, log


def run_main(repo_root, capsys, extra=None):
    argv = ["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root)]
    if extra:
        argv += extra
    capsys.readouterr()
    code = component_gate_runner.main(argv)
    out = capsys.readouterr().out
    return code, out


def test_miss_passing_text_layout(tmp_path, capsys):
    repo_root, log = build_repo(tmp_path, miss_result(), [], LOOP_RESULT)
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
    hit = {
        "hit": True,
        "reason": None,
        "verification_report": VERIFICATION_REPORT,
        "license_scan": license_scan(False),
        "secret_scan": secret_scan(True),
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
        "notes": [],
    }
    repo_root, log = build_repo(tmp_path, hit, [], LOOP_RESULT)
    code, out = run_main(repo_root, capsys)
    assert code == 0
    lines = out.splitlines()
    assert lines[:3] == [
        "comp-foo: provenance hit",
        "license_scan blocked: false",
        "secret_scan flagged: true",
    ]


def test_spec_contradiction_text_layout(tmp_path, capsys):
    contradictions = [{"criterion_id": "AC-FOO-001", "missing": "two vs three"}]
    repo_root, log = build_repo(tmp_path, miss_result("no manifest"), contradictions, LOOP_RESULT)
    code, out = run_main(repo_root, capsys)
    assert code == 1
    lines = out.splitlines()
    assert lines[:3] == [
        "comp-foo: spec_contradiction",
        "license_scan blocked: null",
        "secret_scan flagged: null",
    ]


def test_json_format_is_one_line(tmp_path, capsys):
    repo_root, log = build_repo(tmp_path, miss_result(), [], LOOP_RESULT)
    code, out = run_main(repo_root, capsys, ["--format=json"])
    lines = out.splitlines()
    assert len(lines) == 1
    assert out.count("\n") <= 1
    parsed = json.loads(lines[0])
    assert isinstance(parsed, dict)