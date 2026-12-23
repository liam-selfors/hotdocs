# hotdocs-criterion: sha256:21faff9f01cd2853bf008627c99c405c9c75459d8d8a27bb1caa3eaca911df82
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


SPEC_HASH = "sha256:" + "a" * 64

GATE_VERSIONS = {
    "compiler": "criterion-compiler@1.0.0",
    "generated_test": "generated_test@1.0.0",
    "verifier": "verifier-orchestrator@5.0.0",
    "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
    "secret_scanner": "secret_scanner@4.0.0+detect-secrets.1.5.0",
    "generator": "generator@3.0.0+v11",
}

SPEC_PARTS = {"spec": "sha256:" + "b" * 64, "dependency_code": "sha256:" + "c" * 64}

ASSETS = [
    {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": "sha256:" + "d" * 64,
        "versions": {"python": "3.12.4"},
        "lockfile_sha256": None,
    }
]


def verification_report(overall="pass"):
    return {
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
        "assets": ASSETS,
        "drivers": [],
        "overall": overall,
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
    }


def hit_result(license_blocked, secret_flagged):
    return {
        "hit": True,
        "reason": None,
        "verification_report": verification_report("pass"),
        "license_scan": license_scan(license_blocked),
        "secret_scan": secret_scan(secret_flagged),
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
    }


GENERATION_RESULT = {
    "component_id": "comp-foo",
    "spec_bundle_hash": SPEC_HASH,
    "model": "m",
    "prompt_version": "v11",
    "cache_hit": False,
    "files": {"foo.py": "x = 1\n"},
    "model_call_error": None,
    "refused": None,
    "retry_feedback": None,
    "mode": "single",
    "transcript_sha256": None,
    "turns": 1,
    "tool_calls": 0,
    "isolation": None,
}

PASSING_LOOP = {
    "passed": True,
    "stop_reason": "passed",
    "attempts": [
        {"number": 1, "outcome": "passed", "retry_feedback": [],
         "error_category": None, "surface_ok": True, "overall": "pass",
         "failed_requirements": [], "transcript_sha256": None,
         "reauthored_tests": []}
    ],
    "generation_result": GENERATION_RESULT,
    "verification_report": verification_report("pass"),
    "surface_report": {"ok": True, "findings": []},
}


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def log_helper(log_path):
    return (
        "LOG = " + repr(str(log_path)) + "\n"
        "def _log(name):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(name + '\\n')\n"
    )


def build_repo(tmp_path, check, loop=None, contradictions=None):
    repo = tmp_path / "repo"
    repo.mkdir()
    log = tmp_path / "calls.log"
    head = log_helper(log)

    write(
        repo / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "sealed: true\n"
        "source_path: legacy/foo/\n"
        "---\n\n"
        "# Foo\n\n"
        "## Purpose\n\n"
        "A fixture component.\n",
    )

    write(
        repo / "gen" / "provenance-checker" / "provenance_checker.py",
        head
        + "CHECK = " + repr(check) + "\n"
        + "SPEC_HASH = " + repr(SPEC_HASH) + "\n"
        + "GATE_VERSIONS = " + repr(GATE_VERSIONS) + "\n"
        + "SPEC_PARTS = " + repr(SPEC_PARTS) + "\n"
        + "ASSETS = " + repr(ASSETS) + "\n"
        + "import copy\n"
        "class ProvenanceKey:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = SPEC_HASH\n"
        "        self.spec_bundle_parts = dict(SPEC_PARTS)\n"
        "        self.gate_versions = dict(GATE_VERSIONS)\n"
        "        self.assets = copy.deepcopy(ASSETS)\n"
        "        self.drivers = []\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key')\n"
        "    return None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key')\n"
        "    return ProvenanceKey()\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance')\n"
        "    return copy.deepcopy(CHECK)\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance')\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed',\n"
        "            'verification_report': None, 'license_scan': None, 'secret_scan': None,\n"
        "            'owners': None, 'source_hash': None, 'written_at': None}\n",
    )

    write(
        repo / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        head
        + "SPEC_HASH = " + repr(SPEC_HASH) + "\n"
        + "SPEC_PARTS = " + repr(SPEC_PARTS) + "\n"
        + "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble')\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': SPEC_HASH,\n"
        "            'spec': '', 'interface': '', 'constraints': '',\n"
        "            'dependency_interfaces': {}, 'dependency_context': {},\n"
        "            'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
        "            'hint_code': None, 'spec_bundle_parts': dict(SPEC_PARTS)}\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion')\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id,\n"
        "            'covers': '', 'criterion_text': '', 'requirement_text': '',\n"
        "            'interface': '', 'glossary': '', 'dependency_interfaces': {},\n"
        "            'testing': ''}\n",
    )

    write(
        repo / "gen" / "generation-loop" / "generation_loop.py",
        head
        + "LOOP = " + repr(loop if loop is not None else PASSING_LOOP) + "\n"
        + "import copy\n"
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single',\n"
        "                 max_attempts=3, retry_feedback=None, seed=0, llm_backend=None,\n"
        "                 allow_unisolated_exec=False, on_attempt=None):\n"
        "    _log('run_attempts')\n"
        "    return copy.deepcopy(LOOP)\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures')\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n",
    )

    write(
        repo / "gen" / "provenance-tracker" / "provenance_tracker.py",
        head
        + "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record')\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-a1b2c3', 'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': {}, 'verification': None}\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
        "                    rerun_on_env_drift=False, rerun=None):\n"
        "    _log('check_readiness')\n"
        "    return {'scope': 'whole-corpus', 'ready': True, 'components': {},\n"
        "            'capabilities': {}, 'secret_scan': None, 'not_ready_reasons': []}\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    _log('last_requirement_failures')\n"
        "    return []\n",
    )

    write(
        repo / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py",
        head
        + "REPORT = " + repr(verification_report("pass")) + "\n"
        + "import copy\n"
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify')\n"
        "    return copy.deepcopy(REPORT)\n",
    )

    write(
        repo / "gen" / "license-scanner" / "license_scanner.py",
        head
        + "RESULT = " + repr(license_scan(False)) + "\n"
        + "import copy\n"
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan')\n"
        "    return copy.deepcopy(RESULT)\n"
        "def gate_version(repo_root):\n"
        "    return RESULT['gate_version']\n",
    )

    write(
        repo / "gen" / "secret-scanner" / "secret_scanner.py",
        head
        + "RESULT = " + repr(secret_scan(False)) + "\n"
        + "import copy\n"
        "class AllowlistInvalidError(Exception):\n"
        "    pass\n"
        "def scan(repo_root):\n"
        "    _log('secret_scan')\n"
        "    return copy.deepcopy(RESULT)\n"
        "def scan_files(paths, repo_root=None):\n"
        "    _log('secret_scan_files')\n"
        "    out = copy.deepcopy(RESULT)\n"
        "    out['scope'] = 'precommit'\n"
        "    return out\n"
        "def gate_version(repo_root):\n"
        "    return RESULT['gate_version']\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n",
    )

    write(
        repo / "gen" / "provenance-writer" / "provenance_writer.py",
        head
        + "class MissingInputError(Exception):\n"
        "    pass\n"
        "class InvalidSealedInputError(Exception):\n"
        "    pass\n"
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance')\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance')\n"
        "    return None\n"
        "def code_files(component_id, repo_root):\n"
        "    _log('code_files')\n"
        "    return {}\n",
    )

    write(
        repo / "gen" / "spec-reviewer" / "spec_reviewer.py",
        head
        + "CONTRADICTIONS = " + repr(contradictions if contradictions is not None else []) + "\n"
        + "import copy\n"
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions')\n"
        "    return copy.deepcopy(CONTRADICTIONS)\n"
        "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        "    _log('check')\n"
        "    return {'targets': list(targets), 'criteria_checked': [], 'findings': [],\n"
        "            'gaps': [], 'writable': {}, 'lint_findings': [], 'proposals': [],\n"
        "            'cached': [], 'degraded': False}\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    def judge(term, local_text, glossary_text):\n"
        "        return None\n"
        "    return judge\n"
        "def main(argv=None):\n"
        "    return 0\n",
    )

    return repo, log


def run_main(repo, capsys, extra=None):
    argv = ["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo)]
    if extra:
        argv = argv + list(extra)
    code = component_gate_runner.main(argv)
    out = capsys.readouterr().out
    return code, out


def test_passing_miss_prints_status_attempt_and_scan_lines(tmp_path, capsys):
    repo, log = build_repo(tmp_path, miss_result("no manifest"))
    code, out = run_main(repo, capsys)
    assert code == 0
    lines = out.splitlines()
    assert lines[:4] == [
        "comp-foo: passed",
        "attempt 1: passed",
        "license_scan blocked: false",
        "secret_scan flagged: false",
    ]
    assert "run_attempts" in log.read_text(encoding="utf-8").splitlines()


def test_short_circuiting_hit_prints_hit_and_stored_scans(tmp_path, capsys):
    repo, log = build_repo(tmp_path, hit_result(False, True))
    code, out = run_main(repo, capsys)
    assert code == 0
    lines = out.splitlines()
    assert lines[:3] == [
        "comp-foo: provenance hit",
        "license_scan blocked: false",
        "secret_scan flagged: true",
    ]
    assert "run_attempts" not in log.read_text(encoding="utf-8").splitlines()


def test_spec_contradiction_prints_null_scans_and_exits_1(tmp_path, capsys):
    repo, log = build_repo(
        tmp_path,
        miss_result("no manifest"),
        contradictions=[{"criterion_id": "AC-FOO-001", "missing": "two vs three"}],
    )
    code, out = run_main(repo, capsys)
    assert code == 1
    lines = out.splitlines()
    assert lines[:3] == [
        "comp-foo: spec_contradiction",
        "license_scan blocked: null",
        "secret_scan flagged: null",
    ]
    calls = log.read_text(encoding="utf-8").splitlines()
    assert "open_contradictions" in calls
    assert "run_attempts" not in calls


def test_json_format_prints_exactly_one_json_line(tmp_path, capsys):
    repo, log = build_repo(tmp_path, miss_result("no manifest"))
    code, out = run_main(repo, capsys, ["--format=json"])
    assert code == 0
    lines = out.splitlines()
    assert len(lines) == 1
    assert out.strip("\n") == lines[0]
    parsed = json.loads(lines[0])
    assert isinstance(parsed, dict)
    assert field(parsed, "component_id") == "comp-foo"