# hotdocs-criterion: sha256:5b899b51687f224ad5fa8d66bba71bea005e1f622cfa3ae52fb0b9e4abadcdb8
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


LOG_FN = (
    "def _log(name):\n"
    "    with open(LOG, 'a') as fh:\n"
    "        fh.write(name + '\\n')\n"
    "\n"
)

GATE_VERSIONS = {
    "compiler": "criterion-compiler@1.0.0",
    "generated_test": "generated_test@1.0.0",
    "verifier": "verifier-orchestrator@5.0.0",
    "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
    "secret_scanner": "secret_scanner@4.0.0+detect-secrets.1.5.0",
    "generator": "generator@3.0.0+v11",
}

SPEC_BUNDLE_PARTS = {"spec": "sha256:aa", "dependency_code": "sha256:bb"}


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
        "assets": [],
        "drivers": [],
        "overall": overall,
    }


def license_scan(blocked=False):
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


def secret_scan(flagged=False):
    matches = []
    if flagged:
        matches = [
            {"rule_id": "AWS Access Key", "risk_tier": "high", "file": "gen/foo/config.py", "line": 12}
        ]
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


def miss_check(reason="no manifest"):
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


def hit_check():
    return {
        "hit": True,
        "reason": None,
        "verification_report": verification_report("pass"),
        "license_scan": license_scan(False),
        "secret_scan": secret_scan(True),
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
    }


def passing_run_result():
    generation_result = {
        "component_id": "comp-foo",
        "spec_bundle_hash": "sha256:abc",
        "model": "m",
        "prompt_version": "v12",
        "cache_hit": False,
        "files": {"foo.py": "def f():\n    return 1\n"},
        "model_call_error": None,
        "refused": None,
        "retry_feedback": None,
        "mode": "single",
        "transcript_sha256": None,
        "turns": 1,
        "tool_calls": 0,
        "isolation": None,
    }
    return {
        "passed": True,
        "stop_reason": "passed",
        "attempts": [
            {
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
        ],
        "generation_result": generation_result,
        "verification_report": verification_report("pass"),
        "surface_report": {"ok": True, "findings": []},
    }


CRITERION_BUNDLE = {
    "component_id": "comp-foo",
    "criterion_id": "AC-FOO-001",
    "covers": "R-FOO-001",
    "criterion_text": "",
    "requirement_text": "",
    "interface": "",
    "glossary": "",
    "dependency_interfaces": {},
    "testing": "",
    "fixtures": {},
}


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def build_repo(repo_root, check, run_result, contradictions):
    repo_root = Path(repo_root)
    log = str(repo_root / "calls.log")
    gen = repo_root / "gen"

    _write(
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
        "Foo does foo.\n",
    )

    head = "import types\nLOG = " + repr(log) + "\n" + LOG_FN

    _write(
        gen / "provenance-checker" / "provenance_checker.py",
        head
        + "CHECK = " + repr(check) + "\n"
        + "GATE_VERSIONS = " + repr(GATE_VERSIONS) + "\n"
        + "PARTS = " + repr(SPEC_BUNDLE_PARTS) + "\n"
        + "def current_sealed_key(component_id, repo_root):\n"
        + "    _log('current_sealed_key')\n"
        + "    return None\n"
        + "def current_provenance_key(component_id, repo_root):\n"
        + "    _log('current_provenance_key')\n"
        + "    return types.SimpleNamespace(\n"
        + "        spec_bundle_hash='sha256:abc',\n"
        + "        spec_bundle_parts=dict(PARTS),\n"
        + "        gate_versions=dict(GATE_VERSIONS),\n"
        + "        assets=[" + repr({
            "kind": "python", "path": ".", "definition_sha256": None,
            "adapter_sha256": "sha256:cc", "versions": {"python": "3.12.4"},
            "lockfile_sha256": None,
        }) + "],\n"
        + "        drivers=[],\n"
        + "    )\n"
        + "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        + "    _log('check_provenance')\n"
        + "    return dict(CHECK)\n"
        + "def check_sealed_provenance(component_id, repo_root):\n"
        + "    _log('check_sealed_provenance')\n"
        + "    return " + repr({
            "hit": False, "sealed": False, "reason": "not_sealed",
            "verification_report": None, "license_scan": None, "secret_scan": None,
            "owners": None, "source_hash": None, "written_at": None,
        }) + "\n",
    )

    _write(
        gen / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        head
        + "class PreconditionFailure(Exception):\n"
        + "    pass\n"
        + "def assemble(component_id, repo_root, mode='cold'):\n"
        + "    _log('assemble')\n"
        + "    return " + repr({
            "component_id": "comp-foo",
            "spec_bundle_hash": "sha256:abc",
            "spec": "spec",
            "interface": "interface",
            "constraints": "",
            "dependency_interfaces": {},
            "dependency_context": {},
            "dependency_usage": {},
            "vars": {},
            "glossary": "",
            "hint_code": None,
            "spec_bundle_parts": SPEC_BUNDLE_PARTS,
        }) + "\n"
        + "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        + "    _log('assemble_criterion')\n"
        + "    d = " + repr(CRITERION_BUNDLE) + "\n"
        + "    d['component_id'] = component_id\n"
        + "    d['criterion_id'] = criterion_id\n"
        + "    return d\n",
    )

    _write(
        gen / "generation-loop" / "generation_loop.py",
        head
        + "RUN_RESULT = " + repr(run_result) + "\n"
        + "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        + "    'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        + "    'missing_asset', 'malformed_layout')\n"
        + "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        + "                 retry_feedback=None, seed=0, llm_backend=None,\n"
        + "                 allow_unisolated_exec=False, on_attempt=None):\n"
        + "    _log('run_attempts')\n"
        + "    return RUN_RESULT\n"
        + "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        + "    _log('make_closures')\n"
        + "    def test_author(bundle):\n"
        + "        return {'model_call_error': None, 'file': None}\n"
        + "    def judge(bundle):\n"
        + "        return {'result': 'pass', 'rationale': None}\n"
        + "    return (test_author, judge)\n",
    )

    _write(
        gen / "provenance-tracker" / "provenance_tracker.py",
        head
        + "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        + "    _log('write_attempt_record')\n"
        + "    return {'attempt_id': '2026-01-01T00:00:00Z-a1b2c3', 'component_id': component_id,\n"
        + "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        + "            'generation': {}, 'verification': None}\n"
        + "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *, rerun_on_env_drift=False, rerun=None):\n"
        + "    _log('check_readiness')\n"
        + "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
        + "            'secret_scan': None, 'not_ready_reasons': []}\n"
        + "def last_requirement_failures(component_id, repo_root):\n"
        + "    _log('last_requirement_failures')\n"
        + "    return []\n",
    )

    _write(
        gen / "verifier-orchestrator" / "verifier_orchestrator.py",
        head
        + "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        + "DEFAULT_TEST_TIMEOUT = 300.0\n"
        + "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        + "    _log('verify')\n"
        + "    return " + repr(verification_report("pass")) + "\n",
    )

    _write(
        gen / "license-scanner" / "license_scanner.py",
        head
        + "def scan(component_id, repo_root):\n"
        + "    _log('license_scan')\n"
        + "    return " + repr(license_scan(False)) + "\n"
        + "def gate_version(repo_root):\n"
        + "    return 'license_scanner@4.0.3+9f2c41ab07de'\n",
    )

    _write(
        gen / "secret-scanner" / "secret_scanner.py",
        head
        + "def scan(repo_root):\n"
        + "    _log('secret_scan')\n"
        + "    return " + repr(secret_scan(False)) + "\n"
        + "def scan_files(paths, repo_root=None):\n"
        + "    _log('scan_files')\n"
        + "    return " + repr(secret_scan(False)) + "\n"
        + "def gate_version(repo_root):\n"
        + "    return 'secret_scanner@4.0.0+detect-secrets.1.5.0'\n"
        + "def propose(repo_root):\n"
        + "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n",
    )

    _write(
        gen / "provenance-writer" / "provenance_writer.py",
        head
        + "def write_provenance(component_id, inputs, repo_root):\n"
        + "    _log('write_provenance')\n"
        + "    return None\n"
        + "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        + "    _log('write_sealed_provenance')\n"
        + "    return None\n"
        + "def code_files(component_id, repo_root):\n"
        + "    _log('code_files')\n"
        + "    return {}\n",
    )

    _write(
        gen / "spec-reviewer" / "spec_reviewer.py",
        head
        + "CONTRADICTIONS = " + repr(contradictions) + "\n"
        + "def open_contradictions(component_id, repo_root):\n"
        + "    _log('open_contradictions')\n"
        + "    return [dict(c) for c in CONTRADICTIONS]\n"
        + "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        + "    _log('check')\n"
        + "    return {'targets': list(targets), 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
        + "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
        + "def glossary_judge(model, llm_backend=None):\n"
        + "    def judge(term, local_text, glossary_text):\n"
        + "        return None\n"
        + "    return judge\n"
        + "def main(argv=None):\n"
        + "    return 0\n",
    )
    return repo_root


def run_main(repo_root, capsys, extra=None):
    argv = ["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root)]
    if extra:
        argv = argv + list(extra)
    capsys.readouterr()
    code = component_gate_runner.main(argv)
    out = capsys.readouterr().out
    return code, out


def test_text_output_passed_attempt(tmp_path, capsys):
    repo_root = build_repo(tmp_path, miss_check("no manifest"), passing_run_result(), [])
    code, out = run_main(repo_root, capsys)
    assert code == 0
    lines = out.splitlines()
    assert lines[:4] == [
        "comp-foo: passed",
        "attempt 1: passed",
        "license_scan blocked: false",
        "secret_scan flagged: false",
    ]


def test_text_output_provenance_hit(tmp_path, capsys):
    repo_root = build_repo(tmp_path, hit_check(), passing_run_result(), [])
    code, out = run_main(repo_root, capsys)
    assert code == 0
    lines = out.splitlines()
    assert lines[:3] == [
        "comp-foo: provenance hit",
        "license_scan blocked: false",
        "secret_scan flagged: true",
    ]


def test_text_output_spec_contradiction(tmp_path, capsys):
    contradictions = [{"criterion_id": "AC-FOO-001", "missing": "two vs three"}]
    repo_root = build_repo(tmp_path, miss_check("no manifest"), passing_run_result(), contradictions)
    code, out = run_main(repo_root, capsys)
    assert code == 1
    lines = out.splitlines()
    assert lines[:3] == [
        "comp-foo: spec_contradiction",
        "license_scan blocked: null",
        "secret_scan flagged: null",
    ]


def test_json_output_is_one_line(tmp_path, capsys):
    repo_root = build_repo(tmp_path, miss_check("no manifest"), passing_run_result(), [])
    code, out = run_main(repo_root, capsys, extra=["--format=json"])
    lines = out.splitlines()
    assert len(lines) == 1
    assert out.count("\n") <= 1
    parsed = json.loads(lines[0])
    assert isinstance(parsed, dict)