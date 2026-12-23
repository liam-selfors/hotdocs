# hotdocs-criterion: sha256:183f3dedfffbe22b4f6d30afc0d130bedd4ff6c11cf0dc0338b146ef734ad807
import json
from pathlib import Path

import pytest

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


# ---------------------------------------------------------------- fixtures data

def _verification_report(overall):
    result = "pass" if overall == "pass" else "fail"
    crit = {
        "id": "AC-FOO-001",
        "covers": "R-FOO-001",
        "kind": "generated-test",
        "result": result,
    }
    if result == "fail":
        crit["failure_detail"] = {"message": "x equals 2 failed", "expected": 2, "actual": 1}
        crit["failure_origin"] = "implementation"
    return {
        "component_id": "comp-foo",
        "criteria": [crit],
        "requirement_results": {"R-FOO-001": result},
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


def _miss(reason, code_changes=None):
    return {
        "hit": False,
        "reason": reason,
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
        "environment_changes": [],
        "environment_error": None,
        "code_changes": list(code_changes or []),
    }


def _hit():
    return {
        "hit": True,
        "reason": None,
        "verification_report": _verification_report("pass"),
        "license_scan": _license_scan(),
        "secret_scan": _secret_scan(),
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
    }


MANIFEST = {
    "spec_bundle_hash": "sha256:" + "a" * 64,
    "spec_bundle_parts": {"spec": "sha256:" + "b" * 64, "dependency_code": "sha256:" + "c" * 64},
    "model_pin": "m0",
    "prompt_version": "v9",
    "retry_feedback": None,
    "generation": {
        "mode": "agentic",
        "generator_version": "g@1",
        "transcript_sha256": None,
        "turns": 4,
        "tool_calls": 7,
        "isolation": "seatbelt",
    },
    "attempts": 2,
    "attempt_history": [{"number": 1, "outcome": "passed"}],
    "pipeline_version": "v1",
    "gate_versions": {"compiler": "criterion-compiler@1.0.0"},
    "provenance_hit": False,
    "generated_at": "2026-01-01T00:00:00Z",
    "verification_run_id": "foo-attempt-2",
    "verification_report": _verification_report("pass"),
    "license_scan": _license_scan(),
    "secret_scan": _secret_scan(),
    "assets": [],
    "drivers": [],
    "code_files": {},
}


# ---------------------------------------------------------------- stand-in sources

def _header(log, cfg):
    return (
        "import json\n"
        "LOG = " + repr(str(log)) + "\n"
        "CFG = " + repr(str(cfg)) + "\n"
        "def _log(name):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(json.dumps({'fn': name}) + '\\n')\n"
        "def _cfg():\n"
        "    with open(CFG) as f:\n"
        "        return json.load(f)\n"
    )


PROVENANCE_CHECKER = (
    "class _Obj:\n"
    "    def __init__(self, **kw):\n"
    "        self.__dict__.update(kw)\n"
    "    def __getitem__(self, k):\n"
    "        return getattr(self, k)\n"
    "    def get(self, k, d=None):\n"
    "        return getattr(self, k, d)\n"
    "    def keys(self):\n"
    "        return list(self.__dict__.keys())\n"
    "def current_sealed_key(component_id, repo_root):\n"
    "    _log('current_sealed_key')\n"
    "    return None\n"
    "def current_provenance_key(component_id, repo_root):\n"
    "    _log('current_provenance_key')\n"
    "    return _Obj(\n"
    "        spec_bundle_hash='sha256:' + 'a' * 64,\n"
    "        spec_bundle_parts={'spec': 'sha256:' + 'b' * 64, 'dependency_code': 'sha256:' + 'c' * 64},\n"
    "        gate_versions={'compiler': 'criterion-compiler@1.0.0', 'generated_test': 'generated_test@1.0.0',\n"
    "                       'verifier': 'verifier-orchestrator@5.0.0',\n"
    "                       'license_scanner': 'license_scanner@4.0.0-no-reference-corpus',\n"
    "                       'secret_scanner': 'secret_scanner@4.0.0', 'generator': 'generator@3.0.0+v11'},\n"
    "        assets=[{'kind': 'python', 'path': '.', 'definition_sha256': None,\n"
    "                 'adapter_sha256': 'sha256:' + 'd' * 64, 'versions': {'python': '3.14.6'},\n"
    "                 'lockfile_sha256': None}],\n"
    "        drivers=[],\n"
    "    )\n"
    "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
    "    _log('check_provenance')\n"
    "    return _cfg()['check']\n"
    "def check_sealed_provenance(component_id, repo_root):\n"
    "    _log('check_sealed_provenance')\n"
    "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
    "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None,\n"
    "            'written_at': None}\n"
)

SPEC_BUNDLE_ASSEMBLER = (
    "class PreconditionFailure(Exception):\n"
    "    pass\n"
    "def assemble(component_id, repo_root, mode='cold'):\n"
    "    _log('assemble')\n"
    "    raise AssertionError('generation called')\n"
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    _log('assemble_criterion')\n"
    "    raise AssertionError('generation called')\n"
)

GENERATION_LOOP = (
    "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
    "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
    "                      'missing_asset', 'malformed_layout')\n"
    "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
    "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
    "                 on_attempt=None):\n"
    "    _log('run_attempts')\n"
    "    raise AssertionError('generation called')\n"
    "def make_closures(model, seed, repo_root, llm_backend=None):\n"
    "    _log('make_closures')\n"
    "    def test_author(bundle):\n"
    "        return {'model_call_error': None, 'file': None}\n"
    "    def judge(bundle):\n"
    "        return {'result': 'pass', 'rationale': None}\n"
    "    return (test_author, judge)\n"
)

PROVENANCE_TRACKER = (
    "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
    "    _log('write_attempt_record')\n"
    "    return {'attempt_id': '2026-01-01T00:00:00Z-a1b2c3', 'component_id': component_id,\n"
    "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
    "            'generation': {}, 'verification': None}\n"
    "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
    "                    rerun_on_env_drift=False, rerun=None):\n"
    "    _log('check_readiness')\n"
    "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
    "            'secret_scan': None, 'not_ready_reasons': []}\n"
    "def last_requirement_failures(component_id, repo_root):\n"
    "    _log('last_requirement_failures')\n"
    "    return []\n"
)

VERIFIER_ORCHESTRATOR = (
    "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
    "DEFAULT_TEST_TIMEOUT = 300.0\n"
    "def verify(component_id, repo_root, judge=None, test_author=None):\n"
    "    _log('verify')\n"
    "    return _cfg()['verify']\n"
)

LICENSE_SCANNER = (
    "def scan(component_id, repo_root):\n"
    "    _log('license_scan')\n"
    "    return _cfg()['license']\n"
    "def gate_version(repo_root):\n"
    "    return 'license_scanner@4.0.0-no-reference-corpus'\n"
)

SECRET_SCANNER = (
    "class AllowlistInvalidError(Exception):\n"
    "    pass\n"
    "def scan(repo_root):\n"
    "    _log('secret_scan')\n"
    "    return _cfg()['secret']\n"
    "def scan_files(paths, repo_root=None):\n"
    "    _log('secret_scan_files')\n"
    "    r = _cfg()['secret']\n"
    "    r['scope'] = 'precommit'\n"
    "    return r\n"
    "def gate_version(repo_root):\n"
    "    return 'secret_scanner@4.0.0+detect-secrets.1.5.0'\n"
    "def propose(repo_root):\n"
    "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
)

PROVENANCE_WRITER = (
    "class MissingInputError(Exception):\n"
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
    "    return {}\n"
)

SPEC_REVIEWER = (
    "def open_contradictions(component_id, repo_root):\n"
    "    _log('open_contradictions')\n"
    "    return []\n"
    "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
    "    _log('check')\n"
    "    return {'targets': list(targets), 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
    "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
    "def glossary_judge(model, llm_backend=None):\n"
    "    def judge(term, local_text, glossary_text):\n"
    "        return None\n"
    "    return judge\n"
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


# ---------------------------------------------------------------- helpers

@pytest.fixture
def env(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    log.write_text("")
    cfg = tmp_path / "cfg.json"
    header = _header(log, cfg)
    for (slug, module), body in STAND_INS.items():
        d = repo_root / "gen" / slug
        d.mkdir(parents=True, exist_ok=True)
        (d / (module + ".py")).write_text(header + body)

    (repo_root / "gen" / "foo").mkdir(parents=True, exist_ok=True)
    (repo_root / "gen" / "foo" / "foo.py").write_text("x = 1")
    (repo_root / "gen" / "foo" / ".provenance.json").write_text(json.dumps(MANIFEST, indent=2))
    gt = repo_root / "verification" / "foo" / "generated-test"
    gt.mkdir(parents=True)
    (gt / "test_ac_foo_001.py").write_text("x = 1")
    acc = repo_root / "specs" / "components" / "foo" / "acceptance"
    acc.mkdir(parents=True)
    (acc / "AC-FOO-001.md").write_text(
        "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: generated-test\n\n"
        "```gherkin\nGiven foo\nWhen it runs\nThen x is 1\n```\n"
    )
    return repo_root, log, cfg


def _configure(cfg, check, verify_overall="pass"):
    cfg.write_text(json.dumps({
        "check": check,
        "verify": _verification_report(verify_overall),
        "license": _license_scan(),
        "secret": _secret_scan(),
    }))


def _calls(log):
    return [json.loads(line)["fn"] for line in log.read_text().splitlines() if line.strip()]


def _snapshot(repo_root):
    files = {}
    for top in (repo_root / "gen" / "foo", repo_root / "verification" / "foo"):
        if top.exists():
            for p in sorted(top.rglob("*")):
                if p.is_file():
                    files[p.relative_to(repo_root).as_posix()] = p.read_bytes()
    return files


def _run(repo_root):
    return component_gate_runner.run_component_gates(
        "comp-foo", repo_root, "m", reverify_only=True
    )


def _assert_no_generation(calls):
    assert "assemble" not in calls
    assert "run_attempts" not in calls


# ---------------------------------------------------------------- scenarios

def test_reverify_pass_writes_provenance(env):
    repo_root, log, cfg = env
    _configure(cfg, _miss("hash formula differs"), "pass")

    result = _run(repo_root)
    calls = _calls(log)

    _assert_no_generation(calls)
    assert field(result, "reverified") is True
    assert field(result, "blocked") is False
    assert field(result, "miss_reason") == "hash formula differs"
    assert calls.count("write_provenance") == 1


def test_reverify_fail_blocks_and_keeps_files(env):
    repo_root, log, cfg = env
    _configure(cfg, _miss("hash formula differs"), "fail")
    G = _snapshot(repo_root)

    result = _run(repo_root)
    calls = _calls(log)

    _assert_no_generation(calls)
    assert field(result, "blocked") is True
    assert field(result, "block_reason") == "reverify_failed"
    assert field(result, "miss_reason") == "hash formula differs"
    verification = field(result, "verification")
    assert verification is not None
    if not isinstance(verification, dict) and hasattr(verification, "to_dict"):
        verification = verification.to_dict()
    assert verification == _verification_report("fail")
    assert "write_provenance" not in calls
    assert _snapshot(repo_root) == G


@pytest.mark.parametrize(
    "reason, code_changes",
    [
        ("spec_bundle_hash differs", []),
        ("tests differ", ["gen/foo/foo.py"]),
        ("no manifest", []),
    ],
)
def test_reverify_refused(env, reason, code_changes):
    repo_root, log, cfg = env
    _configure(cfg, _miss(reason, code_changes), "pass")
    G = _snapshot(repo_root)

    result = _run(repo_root)
    calls = _calls(log)

    _assert_no_generation(calls)
    assert field(result, "blocked") is True
    assert field(result, "block_reason") == "reverify_refused"
    assert field(result, "miss_reason") == reason
    assert field(result, "verification") is None
    assert "verify" not in calls
    assert "write_provenance" not in calls
    assert _snapshot(repo_root) == G


def test_short_circuiting_hit(env):
    repo_root, log, cfg = env
    _configure(cfg, _hit(), "pass")

    result = _run(repo_root)
    calls = _calls(log)

    _assert_no_generation(calls)
    assert field(result, "provenance_hit") is True
    assert field(result, "blocked") is False