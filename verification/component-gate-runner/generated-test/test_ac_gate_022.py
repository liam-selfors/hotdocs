# hotdocs-criterion: sha256:4ff216aadf2041592bf7da9ef304c36c2426011e751569650379e3999ff38a73
import json
from pathlib import Path

import pytest

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


PRELUDE_TEMPLATE = (
    "import json\n"
    "LOG = __LOG__\n"
    "CONFIG = __CONFIG__\n"
    "\n"
    "def _rec(name):\n"
    "    with open(LOG, 'a') as f:\n"
    "        f.write(name + '\\n')\n"
    "\n"
    "def _cfg():\n"
    "    with open(CONFIG) as f:\n"
    "        return json.load(f)\n"
    "\n"
)


PROVENANCE_CHECKER = (
    "class _Key:\n"
    "    def __init__(self):\n"
    "        self.spec_bundle_hash = 'sha256:abc'\n"
    "        self.spec_bundle_parts = {'spec': 'sha256:01', 'dependency_code': 'sha256:02'}\n"
    "        self.gate_versions = {\n"
    "            'compiler': 'criterion-compiler@1.0.0',\n"
    "            'generated_test': 'generated_test@1.0.0',\n"
    "            'verifier': 'verifier-orchestrator@2.0.0',\n"
    "            'license_scanner': 'license_scanner@4.0.0-no-reference-corpus',\n"
    "            'secret_scanner': 'secret_scanner@0.0.0',\n"
    "            'generator': 'generator@3.0.0+v11',\n"
    "        }\n"
    "        self.assets = []\n"
    "        self.drivers = []\n"
    "\n"
    "def current_sealed_key(component_id, repo_root):\n"
    "    _rec('current_sealed_key')\n"
    "    return None\n"
    "\n"
    "def current_provenance_key(component_id, repo_root):\n"
    "    _rec('current_provenance_key')\n"
    "    return _Key()\n"
    "\n"
    "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
    "    _rec('check_provenance')\n"
    "    return _cfg()['check']\n"
    "\n"
    "def check_sealed_provenance(component_id, repo_root):\n"
    "    _rec('check_sealed_provenance')\n"
    "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed',\n"
    "            'verification_report': None, 'license_scan': None, 'secret_scan': None,\n"
    "            'owners': None, 'source_hash': None, 'written_at': None}\n"
)

SPEC_BUNDLE_ASSEMBLER = (
    "class PreconditionFailure(Exception):\n"
    "    pass\n"
    "\n"
    "def assemble(component_id, repo_root, mode='cold'):\n"
    "    _rec('assemble')\n"
    "    raise AssertionError('generation called')\n"
    "\n"
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    _rec('assemble_criterion')\n"
    "    raise AssertionError('generation called')\n"
)

GENERATION_LOOP = (
    "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
    "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
    "                      'missing_asset', 'malformed_layout')\n"
    "\n"
    "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
    "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
    "                 on_attempt=None):\n"
    "    _rec('run_attempts')\n"
    "    raise AssertionError('generation called')\n"
    "\n"
    "def make_closures(model, seed, repo_root, llm_backend=None):\n"
    "    _rec('make_closures')\n"
    "    def test_author(bundle):\n"
    "        return {'model_call_error': None, 'file': None}\n"
    "    def judge(bundle):\n"
    "        return {'result': 'pass', 'rationale': None}\n"
    "    return (test_author, judge)\n"
)

PROVENANCE_TRACKER = (
    "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
    "    _rec('write_attempt_record')\n"
    "    return {'attempt_id': '2026-01-01T00:00:00Z-000000', 'component_id': component_id,\n"
    "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
    "            'generation': {}, 'verification': None}\n"
    "\n"
    "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
    "                    rerun_on_env_drift=False, rerun=None):\n"
    "    _rec('check_readiness')\n"
    "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
    "            'secret_scan': None, 'not_ready_reasons': []}\n"
    "\n"
    "def last_requirement_failures(component_id, repo_root):\n"
    "    _rec('last_requirement_failures')\n"
    "    return []\n"
)

VERIFIER_ORCHESTRATOR = (
    "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
    "DEFAULT_TEST_TIMEOUT = 300.0\n"
    "\n"
    "def verify(component_id, repo_root, judge=None, test_author=None):\n"
    "    _rec('verify')\n"
    "    return _cfg()['report']\n"
)

LICENSE_SCANNER = (
    "def scan(component_id, repo_root):\n"
    "    _rec('license_scan')\n"
    "    return {'component_id': component_id,\n"
    "            'gate_version': 'license_scanner@4.0.0-no-reference-corpus',\n"
    "            'evaluated': False, 'reason': 'no-reference-corpus',\n"
    "            'similarity_score': None, 'block_threshold': None, 'blocked': False,\n"
    "            'matches': [], 'notified': False, 'notification_delivery_error': None,\n"
    "            'cache_hit': False}\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return 'license_scanner@4.0.0-no-reference-corpus'\n"
)

SECRET_SCANNER = (
    "def scan(repo_root):\n"
    "    _rec('secret_scan')\n"
    "    return {'scope': 'full', 'gate_version': 'secret_scanner@0.0.0', 'flagged': False,\n"
    "            'matches': [], 'allowed': [], 'digests': [], 'unused_allowlist_entries': [],\n"
    "            'notified': False, 'notification_delivery_error': None, 'cache_hit': False}\n"
    "\n"
    "def scan_files(paths, repo_root=None):\n"
    "    _rec('scan_files')\n"
    "    return {'scope': 'precommit', 'gate_version': 'secret_scanner@0.0.0', 'flagged': False,\n"
    "            'matches': [], 'allowed': [], 'digests': [], 'unused_allowlist_entries': [],\n"
    "            'notified': False, 'notification_delivery_error': None, 'cache_hit': False}\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return 'secret_scanner@0.0.0'\n"
    "\n"
    "def propose(repo_root):\n"
    "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
)

PROVENANCE_WRITER = (
    "def write_provenance(component_id, inputs, repo_root):\n"
    "    _rec('write_provenance')\n"
    "    return None\n"
    "\n"
    "def write_sealed_provenance(component_id, inputs, repo_root):\n"
    "    _rec('write_sealed_provenance')\n"
    "    return None\n"
    "\n"
    "def code_files(component_id, repo_root):\n"
    "    return {}\n"
)

SPEC_REVIEWER = (
    "def open_contradictions(component_id, repo_root):\n"
    "    _rec('open_contradictions')\n"
    "    return []\n"
    "\n"
    "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
    "    _rec('check')\n"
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
)

STAND_INS = {
    ("provenance-checker", "provenance_checker"): PROVENANCE_CHECKER,
    ("spec-bundle-assembler", "spec_bundle_assembler"): SPEC_BUNDLE_ASSEMBLER,
    ("generation-loop", "generation_loop"): GENERATION_LOOP,
    ("provenance-tracker", "provenance_tracker"): PROVENANCE_TRACKER,
    ("verifier-orchestrator", "verifier_orchestrator"): VERIFIER_ORCHESTRATOR,
    ("license-scanner", "license_scanner"): LICENSE_SCANNER,
    ("secret-scanner", "secret_scanner"): SECRET_SCANNER,
    ("provenance-writer", "provenance_writer"): PROVENANCE_WRITER,
    ("spec-reviewer", "spec_reviewer"): SPEC_REVIEWER,
}


def make_report(overall):
    return {
        "component_id": "comp-foo",
        "criteria": [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "generated-test",
             "result": "pass" if overall == "pass" else "fail"},
        ],
        "requirement_results": {"R-FOO-001": "pass" if overall == "pass" else "fail"},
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
        "overall": overall,
    }


def make_check(hit, reason, code_changes=None, report=None):
    return {
        "hit": hit,
        "reason": reason,
        "verification_report": report if hit else None,
        "license_scan": {"blocked": False} if hit else None,
        "secret_scan": {"flagged": False} if hit else None,
        "environment_changes": [],
        "environment_error": None,
        "code_changes": list(code_changes or []),
        "notes": [],
    }


def build_repo(tmp_path, check, report):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    log.write_text("")
    config = tmp_path / "config.json"
    config.write_text(json.dumps({"check": check, "report": report}))

    prelude = PRELUDE_TEMPLATE.replace("__LOG__", repr(str(log))).replace(
        "__CONFIG__", repr(str(config))
    )
    for (slug, module), body in STAND_INS.items():
        d = repo_root / "gen" / slug
        d.mkdir(parents=True)
        (d / (module + ".py")).write_text(prelude + body)

    (repo_root / "gen" / "foo").mkdir(parents=True)
    (repo_root / "gen" / "foo" / "foo.py").write_text("x = 1")
    manifest = {
        "model_pin": "m0",
        "prompt_version": "v9",
        "retry_feedback": None,
        "attempts": 2,
        "attempt_history": [{"number": 1, "outcome": "passed"}],
        "generation": {
            "mode": "agentic",
            "generator_version": "g@1",
            "transcript_sha256": None,
            "turns": 4,
            "tool_calls": 7,
            "isolation": "seatbelt",
        },
    }
    (repo_root / "gen" / "foo" / ".provenance.json").write_text(json.dumps(manifest))

    gt = repo_root / "verification" / "foo" / "generated-test"
    gt.mkdir(parents=True)
    (gt / "test_ac_foo_001.py").write_text("x = 1")

    acc = repo_root / "specs" / "components" / "foo" / "acceptance"
    acc.mkdir(parents=True)
    (acc / "AC-FOO-001.md").write_text(
        "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: generated-test\n"
    )
    return repo_root, log


def snapshot(repo_root):
    files = {}
    for top in (repo_root / "gen" / "foo", repo_root / "verification" / "foo"):
        if top.exists():
            for p in sorted(top.rglob("*")):
                if p.is_file():
                    files[p.relative_to(repo_root).as_posix()] = p.read_bytes()
    return files


def calls(log):
    return [line for line in log.read_text().splitlines() if line]


def run(repo_root):
    return component_gate_runner.run_component_gates(
        "comp-foo", repo_root, "m", reverify_only=True
    )


def assert_no_generation(log):
    c = calls(log)
    assert "assemble" not in c
    assert "run_attempts" not in c


def test_passing_reverification(tmp_path):
    report = make_report("pass")
    repo_root, log = build_repo(tmp_path, make_check(False, "hash formula differs"), report)
    result = run(repo_root)
    assert_no_generation(log)
    assert field(result, "reverified") is True
    assert field(result, "blocked") is False
    assert field(result, "miss_reason") == "hash formula differs"
    assert calls(log).count("write_provenance") == 1


def test_failing_reverification(tmp_path):
    report = make_report("fail")
    repo_root, log = build_repo(tmp_path, make_check(False, "hash formula differs"), report)
    before = snapshot(repo_root)
    result = run(repo_root)
    assert_no_generation(log)
    assert field(result, "blocked") is True
    assert field(result, "block_reason") == "reverify_failed"
    assert field(result, "miss_reason") == "hash formula differs"
    assert field(result, "verification") == report
    assert "write_provenance" not in calls(log)
    assert snapshot(repo_root) == before


@pytest.mark.parametrize(
    "reason, code_changes",
    [
        ("spec_bundle_hash differs", []),
        ("tests differ", ["gen/foo/foo.py"]),
        ("no manifest", []),
    ],
)
def test_refused_reverification(tmp_path, reason, code_changes):
    report = make_report("pass")
    repo_root, log = build_repo(tmp_path, make_check(False, reason, code_changes), report)
    before = snapshot(repo_root)
    result = run(repo_root)
    assert_no_generation(log)
    assert field(result, "blocked") is True
    assert field(result, "block_reason") == "reverify_refused"
    assert field(result, "miss_reason") == reason
    assert field(result, "verification") is None
    c = calls(log)
    assert "verify" not in c
    assert "write_provenance" not in c
    assert snapshot(repo_root) == before


def test_short_circuiting_hit(tmp_path):
    report = make_report("pass")
    repo_root, log = build_repo(tmp_path, make_check(True, None, [], report), report)
    result = run(repo_root)
    assert_no_generation(log)
    assert field(result, "provenance_hit") is True
    assert field(result, "blocked") is False