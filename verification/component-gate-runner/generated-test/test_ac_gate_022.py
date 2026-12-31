# hotdocs-criterion: sha256:562d11dc1d3ef6acc7115d313cdd1024ae535aa163b5aa113531bade56246d47
import json
from pathlib import Path

import pytest

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def make_v(overall):
    return {
        "component_id": "comp-foo",
        "criteria": [],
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


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_repo(repo_root, log, check_result, verify_report):
    common = (
        "import json\n"
        "LOG = " + repr(str(log)) + "\n"
        "def _rec(name, *args, **kwargs):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps({'name': name, 'args': [repr(a) for a in args], "
        "'kwargs': {k: repr(v) for k, v in kwargs.items()}}) + '\\n')\n"
    )

    gen = repo_root / "gen"

    _write(
        gen / "provenance-checker" / "provenance_checker.py",
        common
        + "CHECK = " + repr(check_result) + "\n"
        "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:h'\n"
        "        self.spec_bundle_parts = {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}\n"
        "        self.gate_versions = {'verifier': 'v@1'}\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "        self.indirect_code = {}\n"
        "        self.testing_hash = 'sha256:e'\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _rec('current_sealed_key', component_id, repo_root)\n"
        "    return None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _rec('current_provenance_key', component_id, repo_root)\n"
        "    return _Key()\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _rec('check_provenance', component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts)\n"
        "    return CHECK\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _rec('check_sealed_provenance', component_id, repo_root)\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None,\n"
        "            'written_at': None}\n",
    )

    _write(
        gen / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        common
        + "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _rec('assemble', component_id, repo_root, mode=mode)\n"
        "    raise AssertionError('generation called')\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _rec('assemble_criterion', component_id, criterion_id, repo_root)\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': 'R-FOO-001',\n"
        "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
        "            'dependency_interfaces': {}, 'testing': '', 'fixtures': {}}\n"
        "def criterion_headers(component_id, repo_root):\n"
        "    _rec('criterion_headers', component_id, repo_root)\n"
        "    return {}\n",
    )

    _write(
        gen / "generation-loop" / "generation_loop.py",
        common
        + "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
        "    _rec('run_attempts', component_id, repo_root, model)\n"
        "    raise AssertionError('generation called')\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _rec('make_closures', model, seed, repo_root, llm_backend)\n"
        "    def test_author(bundle):\n"
        "        _rec('test_author')\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        _rec('judge')\n"
        "        return {'result': 'pass', 'rationale': ''}\n"
        "    return (test_author, judge)\n",
    )

    _write(
        gen / "provenance-tracker" / "provenance_tracker.py",
        common
        + "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _rec('write_attempt_record', component_id)\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-aaaaaa', 'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': {}, 'verification': None}\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
        "                    rerun_on_env_drift=False, rerun=None):\n"
        "    _rec('check_readiness', repo_root)\n"
        "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
        "            'secret_scan': None, 'not_ready_reasons': [], 'notes': []}\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    _rec('last_requirement_failures', component_id, repo_root)\n"
        "    return []\n",
    )

    _write(
        gen / "verifier-orchestrator" / "verifier_orchestrator.py",
        common
        + "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "REPORT = " + repr(verify_report) + "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):\n"
        "    _rec('verify', component_id, repo_root, judge=judge, test_author=test_author, mutate=mutate)\n"
        "    return REPORT\n",
    )

    _write(
        gen / "license-scanner" / "license_scanner.py",
        common
        + "RESULT = " + repr(make_l()) + "\n"
        "def scan(component_id, repo_root):\n"
        "    _rec('license_scan', component_id, repo_root)\n"
        "    return RESULT\n"
        "def gate_version(repo_root):\n"
        "    return 'ls@1'\n",
    )

    _write(
        gen / "secret-scanner" / "secret_scanner.py",
        common
        + "RESULT = " + repr(make_s()) + "\n"
        "def scan(repo_root):\n"
        "    _rec('secret_scan', repo_root)\n"
        "    return RESULT\n"
        "def scan_files(paths, repo_root=None):\n"
        "    _rec('scan_files', paths, repo_root)\n"
        "    return RESULT\n"
        "def gate_version(repo_root):\n"
        "    return 'ss@1'\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n",
    )

    _write(
        gen / "provenance-writer" / "provenance_writer.py",
        common
        + "def write_provenance(component_id, inputs, repo_root):\n"
        "    _rec('write_provenance', component_id, inputs, repo_root)\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _rec('write_sealed_provenance', component_id, inputs, repo_root)\n"
        "    return None\n"
        "def code_files(component_id, repo_root):\n"
        "    _rec('code_files', component_id, repo_root)\n"
        "    return {}\n",
    )

    _write(
        gen / "spec-reviewer" / "spec_reviewer.py",
        common
        + "def open_contradictions(component_id, repo_root):\n"
        "    _rec('open_contradictions', component_id, repo_root)\n"
        "    return []\n"
        "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        "    _rec('check', targets, repo_root)\n"
        "    return {'targets': targets, 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
        "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    def judge(term, local_text, glossary_text):\n"
        "        return None\n"
        "    return judge\n"
        "def main(argv=None):\n"
        "    return 0\n",
    )

    # The committed manifest (testing.md "The committed manifest").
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
    _write(gen / "foo" / ".provenance.json", json.dumps(manifest))
    _write(gen / "foo" / "foo.py", "x = 1")
    _write(
        repo_root / "verification" / "foo" / "generated-test" / "test_ac_foo_001.py",
        "x = 1",
    )
    _write(
        repo_root / "specs" / "components" / "foo" / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n\nKind: generated-test\n",
    )


def snapshot(repo_root):
    files = {}
    for top in (repo_root / "gen" / "foo", repo_root / "verification" / "foo"):
        if not top.exists():
            continue
        for p in sorted(top.rglob("*")):
            if p.is_file():
                files[p.relative_to(repo_root).as_posix()] = p.read_bytes()
    return files


def calls(log):
    if not log.exists():
        return []
    out = []
    for line in log.read_text(encoding="utf-8").splitlines():
        if line.strip():
            out.append(json.loads(line)["name"])
    return out


def run(repo_root):
    return component_gate_runner.run_component_gates(
        "comp-foo", repo_root, "m", reverify_only=True
    )


def assert_no_generation(log):
    names = calls(log)
    assert "assemble" not in names
    assert "run_attempts" not in names


def test_reverify_pass_hash_formula_differs(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    build_repo(
        repo_root, log, make_miss("hash formula differs", []), make_v("pass")
    )
    snapshot(repo_root)  # G taken before the call
    result = run(repo_root)
    assert field(result, "reverified") is True
    assert field(result, "blocked") is False
    assert field(result, "miss_reason") == "hash formula differs"
    assert calls(log).count("write_provenance") == 1
    assert_no_generation(log)


def test_reverify_fail_is_blocked_reverify_failed(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    report = make_v("fail")
    build_repo(repo_root, log, make_miss("hash formula differs", []), report)
    g = snapshot(repo_root)
    result = run(repo_root)
    assert field(result, "blocked") is True
    assert field(result, "block_reason") == "reverify_failed"
    assert field(result, "miss_reason") == "hash formula differs"
    assert field(result, "verification") == report
    assert calls(log).count("write_provenance") == 0
    assert snapshot(repo_root) == g
    assert_no_generation(log)


@pytest.mark.parametrize(
    "reason,code_changes",
    [
        ("spec_bundle_hash differs", []),
        ("tests differ", ["gen/foo/foo.py"]),
        ("no manifest", []),
    ],
)
def test_reverify_refused(tmp_path, reason, code_changes):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    build_repo(repo_root, log, make_miss(reason, code_changes), make_v("pass"))
    g = snapshot(repo_root)
    result = run(repo_root)
    assert field(result, "blocked") is True
    assert field(result, "block_reason") == "reverify_refused"
    assert field(result, "miss_reason") == reason
    assert field(result, "verification") is None
    names = calls(log)
    assert "verify" not in names
    assert "write_provenance" not in names
    assert snapshot(repo_root) == g
    assert_no_generation(log)


def test_short_circuiting_hit(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    build_repo(repo_root, log, make_hit(), make_v("pass"))
    snapshot(repo_root)
    result = run(repo_root)
    assert field(result, "provenance_hit") is True
    assert field(result, "blocked") is False
    assert_no_generation(log)