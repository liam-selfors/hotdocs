# hotdocs-criterion: sha256:42fd1bb53043164651044461ff54d676f8072a6fa96124e2bc8203773eba24d7
import copy
import json
from pathlib import Path

import pytest

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


MANIFEST = {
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


def make_v(overall):
    criteria = []
    if overall == "fail":
        criteria = [
            {
                "id": "AC-FOO-001",
                "covers": "R-FOO-001",
                "kind": "generated-test",
                "result": "fail",
                "failure_detail": {"message": "m", "expected": 1, "actual": 2},
                "failure_origin": "implementation",
            }
        ]
    return {
        "component_id": "comp-foo",
        "criteria": criteria,
        "requirement_results": {},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": 1.0,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 10,
        "mutation_killed": 10,
        "mutation_survivors": [],
        "assets": [],
        "drivers": [],
        "containment": "contained by the caller",
        "overall": overall,
    }


def make_l():
    return {
        "component_id": "comp-foo",
        "gate_version": "ls@1",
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


def make_s():
    return {
        "scope": "full",
        "gate_version": "ss@1",
        "flagged": False,
        "matches": [],
        "allowed": [],
        "digests": [],
        "unused_allowlist_entries": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def make_miss(reason, code_changes):
    return {
        "hit": False,
        "reason": reason,
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
        "environment_changes": [],
        "environment_error": None,
        "code_changes": list(code_changes),
        "notes": [],
    }


def make_hit():
    return {
        "hit": True,
        "reason": None,
        "verification_report": make_v("pass"),
        "license_scan": make_l(),
        "secret_scan": make_s(),
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
        "notes": [],
    }


def header(log):
    return (
        "import copy\n"
        "import json\n"
        "_LOG = " + repr(str(log)) + "\n"
        "\n"
        "def _log(name):\n"
        "    with open(_LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps({'fn': name}) + '\\n')\n"
        "\n"
    )


def write_module(repo_root, slug, source):
    module = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(source, encoding="utf-8")


PROVENANCE_CHECKER_BODY = (
    "class _Key:\n"
    "    def __init__(self):\n"
    "        self.spec_bundle_hash = 'sha256:h'\n"
    "        self.spec_bundle_parts = {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}\n"
    "        self.gate_versions = {'verifier': 'v@1'}\n"
    "        self.assets = []\n"
    "        self.drivers = []\n"
    "        self.indirect_code = {}\n"
    "        self.testing_hash = 'sha256:e'\n"
    "    def __getitem__(self, name):\n"
    "        return getattr(self, name)\n"
    "    def get(self, name, default=None):\n"
    "        return getattr(self, name, default)\n"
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
    "    return copy.deepcopy(CHECK)\n"
    "\n"
    "def check_sealed_provenance(component_id, repo_root):\n"
    "    _log('check_sealed_provenance')\n"
    "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed',\n"
    "            'verification_report': None, 'license_scan': None, 'secret_scan': None,\n"
    "            'owners': None, 'source_hash': None, 'written_at': None}\n"
)

ASSEMBLER_BODY = (
    "class PreconditionFailure(Exception):\n"
    "    pass\n"
    "\n"
    "def assemble(component_id, repo_root, mode='cold'):\n"
    "    _log('assemble')\n"
    "    raise AssertionError('generation called')\n"
    "\n"
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    _log('assemble_criterion')\n"
    "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': 'R-FOO-001',\n"
    "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
    "            'dependency_interfaces': {}, 'testing': '', 'fixtures': {}}\n"
    "\n"
    "def criterion_headers(component_id, repo_root):\n"
    "    _log('criterion_headers')\n"
    "    return {}\n"
)

LOOP_BODY = (
    "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
    "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
    "                      'missing_asset', 'malformed_layout')\n"
    "\n"
    "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
    "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
    "                 on_attempt=None):\n"
    "    _log('run_attempts')\n"
    "    raise AssertionError('generation called')\n"
    "\n"
    "def make_closures(model, seed, repo_root, llm_backend=None):\n"
    "    _log('make_closures')\n"
    "    def test_author(bundle):\n"
    "        return {'model_call_error': None, 'file': None}\n"
    "    def judge(bundle):\n"
    "        return {'result': 'pass', 'rationale': None}\n"
    "    return (test_author, judge)\n"
)

VERIFIER_BODY = (
    "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
    "DEFAULT_TEST_TIMEOUT = 300.0\n"
    "\n"
    "def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):\n"
    "    _log('verify')\n"
    "    return copy.deepcopy(VREPORT)\n"
)

LICENSE_BODY = (
    "def scan(component_id, repo_root):\n"
    "    _log('license_scan')\n"
    "    return copy.deepcopy(LRESULT)\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return 'ls@1'\n"
)

SECRET_BODY = (
    "class AllowlistInvalidError(Exception):\n"
    "    pass\n"
    "\n"
    "def scan(repo_root):\n"
    "    _log('secret_scan')\n"
    "    return copy.deepcopy(SRESULT)\n"
    "\n"
    "def scan_files(paths, repo_root=None):\n"
    "    _log('secret_scan_files')\n"
    "    r = copy.deepcopy(SRESULT)\n"
    "    r['scope'] = 'precommit'\n"
    "    return r\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return 'ss@1'\n"
    "\n"
    "def propose(repo_root):\n"
    "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
)

WRITER_BODY = (
    "class MissingInputError(Exception):\n"
    "    pass\n"
    "\n"
    "class InvalidSealedInputError(Exception):\n"
    "    pass\n"
    "\n"
    "def write_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_provenance')\n"
    "    return None\n"
    "\n"
    "def write_sealed_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_sealed_provenance')\n"
    "    return None\n"
    "\n"
    "def code_files(component_id, repo_root):\n"
    "    _log('code_files')\n"
    "    return {}\n"
)

REVIEWER_BODY = (
    "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
    "    _log('spec_check')\n"
    "    return {'targets': list(targets), 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
    "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
    "\n"
    "def glossary_judge(model, llm_backend=None):\n"
    "    def judge(term, local_text, glossary_text):\n"
    "        return None\n"
    "    return judge\n"
    "\n"
    "def open_contradictions(component_id, repo_root):\n"
    "    _log('open_contradictions')\n"
    "    return []\n"
    "\n"
    "def main(argv=None):\n"
    "    return 0\n"
)

TRACKER_BODY = (
    "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
    "    _log('write_attempt_record')\n"
    "    return {'attempt_id': '2026-01-01T00:00:00Z-a1b2c3', 'component_id': component_id,\n"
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
    "    return []\n"
    "\n"
    "def main(argv=None):\n"
    "    return 0\n"
)


def build_repo(tmp_path, check, verify_overall):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    log.write_text("", encoding="utf-8")

    (repo_root / "gen" / "foo").mkdir(parents=True)
    (repo_root / "gen" / "foo" / ".provenance.json").write_text(
        json.dumps(MANIFEST), encoding="utf-8"
    )
    (repo_root / "gen" / "foo" / "foo.py").write_text("x = 1", encoding="utf-8")
    test_dir = repo_root / "verification" / "foo" / "generated-test"
    test_dir.mkdir(parents=True)
    (test_dir / "test_ac_foo_001.py").write_text("x = 1", encoding="utf-8")
    acc = repo_root / "specs" / "components" / "foo" / "acceptance"
    acc.mkdir(parents=True)
    (acc / "AC-FOO-001.md").write_text(
        "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: generated-test\n", encoding="utf-8"
    )

    h = header(log)
    write_module(
        repo_root,
        "provenance-checker",
        h + "CHECK = " + repr(check) + "\n\n" + PROVENANCE_CHECKER_BODY,
    )
    write_module(repo_root, "spec-bundle-assembler", h + ASSEMBLER_BODY)
    write_module(repo_root, "generation-loop", h + LOOP_BODY)
    write_module(
        repo_root,
        "verifier-orchestrator",
        h + "VREPORT = " + repr(make_v(verify_overall)) + "\n\n" + VERIFIER_BODY,
    )
    write_module(
        repo_root,
        "license-scanner",
        h + "LRESULT = " + repr(make_l()) + "\n\n" + LICENSE_BODY,
    )
    write_module(
        repo_root,
        "secret-scanner",
        h + "SRESULT = " + repr(make_s()) + "\n\n" + SECRET_BODY,
    )
    write_module(repo_root, "provenance-writer", h + WRITER_BODY)
    write_module(repo_root, "spec-reviewer", h + REVIEWER_BODY)
    write_module(repo_root, "provenance-tracker", h + TRACKER_BODY)
    return repo_root, log


def calls(log):
    out = []
    for line in log.read_text(encoding="utf-8").splitlines():
        if line.strip():
            out.append(json.loads(line)["fn"])
    return out


def snapshot(repo_root):
    files = {}
    for top in (repo_root / "gen" / "foo", repo_root / "verification" / "foo"):
        if top.exists():
            for p in sorted(top.rglob("*")):
                if p.is_file():
                    files[p.relative_to(repo_root).as_posix()] = p.read_bytes()
    return files


def run(repo_root):
    return component_gate_runner.run_component_gates(
        "comp-foo", repo_root, "m", reverify_only=True
    )


def assert_no_generation(log):
    c = calls(log)
    assert "assemble" not in c
    assert "run_attempts" not in c


def test_reverify_passes(tmp_path):
    repo_root, log = build_repo(
        tmp_path, make_miss("hash formula differs", []), "pass"
    )
    result = run(repo_root)
    assert_no_generation(log)
    assert field(result, "reverified") is True
    assert field(result, "blocked") is False
    assert field(result, "miss_reason") == "hash formula differs"
    assert calls(log).count("write_provenance") == 1


def test_reverify_fails(tmp_path):
    repo_root, log = build_repo(
        tmp_path, make_miss("hash formula differs", []), "fail"
    )
    before = snapshot(repo_root)
    result = run(repo_root)
    assert_no_generation(log)
    assert field(result, "blocked") is True
    assert field(result, "block_reason") == "reverify_failed"
    assert field(result, "miss_reason") == "hash formula differs"
    verification = field(result, "verification")
    if not isinstance(verification, dict) and hasattr(verification, "to_dict"):
        verification = verification.to_dict()
    assert verification == make_v("fail")
    assert "write_provenance" not in calls(log)
    assert snapshot(repo_root) == before


@pytest.mark.parametrize(
    "reason,code_changes",
    [
        ("spec_bundle_hash differs", []),
        ("tests differ", ["gen/foo/foo.py"]),
        ("no manifest", []),
    ],
)
def test_reverify_refused(tmp_path, reason, code_changes):
    repo_root, log = build_repo(tmp_path, make_miss(reason, code_changes), "pass")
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
    repo_root, log = build_repo(tmp_path, make_hit(), "pass")
    result = run(repo_root)
    assert_no_generation(log)
    assert field(result, "provenance_hit") is True
    assert field(result, "blocked") is False