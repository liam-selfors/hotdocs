# hotdocs-criterion: sha256:8b997215b697eec20c2ad4d6aef1beda2d5a52cc6f323c1dcf872490863ceb13
import json
from pathlib import Path

import component_gate_runner


TEST_REL = ("verification", "foo", "generated-test", "test_ac_foo_001.py")


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _verification_report():
    return {
        "component_id": "comp-foo",
        "criteria": [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "generated-test", "result": "pass"}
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


def _miss_result():
    return {
        "hit": False,
        "reason": "spec changed",
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
    }


def _hit_result():
    return {
        "hit": True,
        "reason": None,
        "verification_report": _verification_report(),
        "license_scan": {"blocked": False},
        "secret_scan": _secret_scan(),
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
    }


def _header(log_path):
    return (
        "import json\n"
        "from pathlib import Path\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "TEST_REL = " + repr(TEST_REL) + "\n"
        "def _log(fn, **kw):\n"
        "    entry = {'fn': fn}\n"
        "    entry.update(kw)\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(json.dumps(entry) + '\\n')\n"
        "def _test_exists(repo_root):\n"
        "    return Path(repo_root).joinpath(*TEST_REL).exists()\n"
    )


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def _build_repo(tmp_path, check_result, with_manifest):
    repo_root = tmp_path / "repo"
    log_path = tmp_path / "calls.log"
    head = _header(log_path)

    _write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [team]\n"
        "depends_on: []\n"
        "---\n\n# Foo\n\n## Purpose\n\nFoo does foo.\n",
    )
    _write(
        repo_root / "specs" / "components" / "foo" / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n\n**R-FOO-001** — foo MUST foo.\n",
    )
    _write(
        repo_root / "specs" / "components" / "foo" / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: generated-test\n\n"
        "```gherkin\nGiven a foo\nWhen foo runs\nThen it foos\n```\n",
    )
    _write(repo_root.joinpath(*TEST_REL), "def test_x():\n    assert True\n")

    if with_manifest:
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
        _write(repo_root / "gen" / "foo" / ".provenance.json", json.dumps(manifest))

    gen = repo_root / "gen"

    _write(
        gen / "provenance-checker" / "provenance_checker.py",
        head
        + "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:' + 'a' * 64\n"
        "        self.spec_bundle_parts = {'spec': 'sha256:' + 'b' * 64, 'dependency_code': 'sha256:' + 'c' * 64}\n"
        "        self.gate_versions = {'compiler': 'criterion-compiler@1.0.0', 'generated_test': 'generated_test@1.0.0',"
        " 'verifier': 'verifier-orchestrator@5.0.0', 'license_scanner': 'license_scanner@4.0.0-no-reference-corpus',"
        " 'secret_scanner': 'secret_scanner@4.0.0', 'generator': 'generator@3.0.0+v11'}\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key')\n"
        "    return None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key')\n"
        "    return _Key()\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance')\n"
        "    return " + repr(check_result) + "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance')\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,"
        " 'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None, 'written_at': None}\n",
    )

    _write(
        gen / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        head
        + "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble')\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:' + 'a' * 64, 'spec': '',"
        " 'interface': '', 'constraints': '', 'dependency_interfaces': {}, 'dependency_context': {},"
        " 'dependency_usage': {}, 'vars': {}, 'glossary': '', 'hint_code': None,"
        " 'spec_bundle_parts': {'spec': 'sha256:' + 'b' * 64, 'dependency_code': 'sha256:' + 'c' * 64}}\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion')\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': 'R-FOO-001',"
        " 'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',"
        " 'dependency_interfaces': {}, 'testing': ''}\n",
    )

    gen_result = {
        "component_id": "comp-foo",
        "spec_bundle_hash": "sha256:" + "a" * 64,
        "model": "m",
        "prompt_version": "v12",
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
    loop_result = {
        "passed": True,
        "stop_reason": "passed",
        "attempts": [
            {"number": 1, "outcome": "passed", "retry_feedback": [], "error_category": None,
             "surface_ok": True, "overall": "pass", "failed_requirements": [],
             "transcript_sha256": None, "reauthored_tests": []}
        ],
        "generation_result": gen_result,
        "verification_report": _verification_report(),
        "surface_report": {"ok": True, "findings": []},
    }
    _write(
        gen / "generation-loop" / "generation_loop.py",
        head
        + "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',"
        " 'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file', 'missing_asset', 'malformed_layout')\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,"
        " retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False, on_attempt=None):\n"
        "    _log('run_attempts', existed=_test_exists(repo_root))\n"
        "    return " + repr(loop_result) + "\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures')\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n",
    )

    _write(
        gen / "provenance-tracker" / "provenance_tracker.py",
        head
        + "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record')\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-a1b2c3', 'component_id': component_id,"
        " 'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,"
        " 'generation': {}, 'verification': None}\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,"
        " rerun_on_env_drift=False, rerun=None):\n"
        "    _log('check_readiness')\n"
        "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},"
        " 'secret_scan': None, 'not_ready_reasons': []}\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    _log('last_requirement_failures')\n"
        "    return []\n",
    )

    _write(
        gen / "verifier-orchestrator" / "verifier_orchestrator.py",
        head
        + "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify', existed=_test_exists(repo_root))\n"
        "    return " + repr(_verification_report()) + "\n",
    )

    _write(
        gen / "license-scanner" / "license_scanner.py",
        head
        + "def scan(component_id, repo_root):\n"
        "    _log('license_scan')\n"
        "    return " + repr(_license_scan()) + "\n"
        "def gate_version(repo_root):\n"
        "    return 'license_scanner@4.0.0-no-reference-corpus'\n",
    )

    _write(
        gen / "secret-scanner" / "secret_scanner.py",
        head
        + "def scan(repo_root):\n"
        "    _log('secret_scan')\n"
        "    return " + repr(_secret_scan()) + "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    _log('secret_scan_files')\n"
        "    return " + repr(_secret_scan()) + "\n"
        "def gate_version(repo_root):\n"
        "    return 'secret_scanner@4.0.0+detect-secrets.1.5.0'\n"
        "def propose(repo_root):\n"
        "    _log('propose')\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n",
    )

    _write(
        gen / "provenance-writer" / "provenance_writer.py",
        head
        + "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance')\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance')\n"
        "    return None\n"
        "def code_files(component_id, repo_root):\n"
        "    _log('code_files')\n"
        "    return {}\n",
    )

    _write(
        gen / "spec-reviewer" / "spec_reviewer.py",
        head
        + "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions')\n"
        "    return []\n"
        "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        "    _log('check')\n"
        "    return {'targets': list(targets), 'criteria_checked': [], 'findings': [], 'gaps': [],"
        " 'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    def judge(term, local_text, glossary_text):\n"
        "        return None\n"
        "    return judge\n"
        "def main(argv=None):\n"
        "    return 0\n",
    )

    return repo_root, log_path


def _calls(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text().splitlines() if line.strip()]


def _named(calls, name):
    return [c for c in calls if c["fn"] == name]


def test_miss_deletes_reauthored_test_before_run_attempts(tmp_path):
    repo_root, log_path = _build_repo(tmp_path, _miss_result(), with_manifest=False)
    component_gate_runner.main([
        "generate", "comp-foo", "--model=m", "--reauthor=AC-FOO-001",
        "--repo-root=" + str(repo_root),
    ])
    runs = _named(_calls(log_path), "run_attempts")
    assert len(runs) >= 1
    assert runs[0]["existed"] is False


def test_hit_with_reauthor_reverifies_after_deleting_test(tmp_path):
    repo_root, log_path = _build_repo(tmp_path, _hit_result(), with_manifest=True)
    code = component_gate_runner.main([
        "generate", "comp-foo", "--model=m", "--reauthor=AC-FOO-001",
        "--repo-root=" + str(repo_root),
    ])
    calls = _calls(log_path)
    assert code == 0
    verifies = _named(calls, "verify")
    assert len(verifies) >= 1
    assert verifies[0]["existed"] is False
    assert _named(calls, "run_attempts") == []
    assert len(_named(calls, "write_provenance")) == 1


def test_hit_without_reauthor_short_circuits_and_keeps_test(tmp_path):
    repo_root, log_path = _build_repo(tmp_path, _hit_result(), with_manifest=True)
    code = component_gate_runner.main([
        "generate", "comp-foo", "--model=m",
        "--repo-root=" + str(repo_root),
    ])
    calls = _calls(log_path)
    assert code == 0
    assert repo_root.joinpath(*TEST_REL).exists()
    assert _named(calls, "verify") == []
    assert _named(calls, "write_provenance") == []


def test_reauthor_unknown_criterion_is_usage_error(tmp_path, capsys):
    repo_root, log_path = _build_repo(tmp_path, _hit_result(), with_manifest=True)
    capsys.readouterr()
    code = component_gate_runner.main([
        "generate", "comp-foo", "--model=m", "--reauthor=AC-FOO-009",
        "--repo-root=" + str(repo_root),
    ])
    err = capsys.readouterr().err
    assert code == 2
    lines = err.splitlines()
    assert lines, "expected a usage error line on stderr"
    first = lines[0]
    assert first.startswith("usage error: ")
    assert "AC-FOO-009 is not a generated-test criterion of comp-foo" in first
    assert _calls(log_path) == []