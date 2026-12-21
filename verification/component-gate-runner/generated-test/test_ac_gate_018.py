# hotdocs-criterion: sha256:361ab605f64ec6b4bb7cdcf447e56b0bdee4ccc938829b6595aa6d8b1a85749b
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
    "mutation_score": 0.92,
    "mutation_error": None,
    "mutation_threshold": 0.8,
    "mutation_mutants": 25,
    "mutation_killed": 23,
    "mutation_survivors": [],
    "assets": [
        {"kind": "python", "path": ".", "definition_sha256": None,
         "adapter_sha256": "sha256:" + "0" * 64, "versions": {"python": "3.12.4"},
         "lockfile_sha256": None},
    ],
    "drivers": [],
    "overall": "pass",
}

LICENSE_SCAN = {
    "component_id": "comp-foo",
    "gate_version": "license_scanner@4.0.3+9f2c41ab07de",
    "evaluated": True,
    "reason": None,
    "similarity_score": 0.1,
    "block_threshold": 0.7,
    "blocked": False,
    "matches": [],
    "notified": False,
    "notification_delivery_error": None,
    "cache_hit": False,
}

SECRET_CLEAN = {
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

SECRET_FLAGGED = {
    "scope": "full",
    "gate_version": "secret_scanner@4.0.0+detect-secrets.1.5.0",
    "flagged": True,
    "matches": [
        {"rule_id": "AWS Access Key", "risk_tier": "high", "file": "gen/foo/config.py", "line": 12},
    ],
    "allowed": [],
    "digests": [],
    "unused_allowlist_entries": [],
    "notified": False,
    "notification_delivery_error": None,
    "cache_hit": False,
}

GENERATION_RESULT = {
    "component_id": "comp-foo",
    "spec_bundle_hash": "sha256:" + "a" * 64,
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

LOOP_RESULT = {
    "passed": True,
    "stop_reason": "passed",
    "attempts": [ATTEMPT],
    "generation_result": GENERATION_RESULT,
    "verification_report": VERIFICATION_REPORT,
    "surface_report": {"ok": True, "findings": []},
}

MISS = {
    "hit": False,
    "reason": "no manifest",
    "verification_report": None,
    "license_scan": None,
    "secret_scan": None,
    "environment_changes": [],
}

HIT_FLAGGED = {
    "hit": True,
    "reason": None,
    "verification_report": VERIFICATION_REPORT,
    "license_scan": LICENSE_SCAN,
    "secret_scan": SECRET_FLAGGED,
    "environment_changes": [],
}

GATE_VERSIONS = {
    "compiler": "criterion-compiler@1.0.0",
    "generated_test": "generated_test@1.0.0",
    "verifier": "verifier-orchestrator@5.0.0",
    "license_scanner": "license_scanner@4.0.3+9f2c41ab07de",
    "secret_scanner": "secret_scanner@4.0.0+detect-secrets.1.5.0",
    "generator": "generator@3.0.0+v11",
}

SPEC_BUNDLE_PARTS = {"spec": "sha256:" + "b" * 64, "dependency_code": "sha256:" + "c" * 64}


def _log_header(log):
    return (
        "import json\n"
        "import types\n"
        "LOG = " + repr(str(log)) + "\n"
        "def _log(name, **kw):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(json.dumps({'call': name, 'args': {k: repr(v) for k, v in kw.items()}}) + '\\n')\n"
    )


def _write_module(repo_root, slug, source):
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (slug.replace("-", "_") + ".py")).write_text(source)


def _setup(repo_root, check_result, contradictions, secret_scan):
    log = repo_root / "calls.log"
    head = _log_header(log)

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

    key_src = (
        "types.SimpleNamespace(spec_bundle_hash=" + repr("sha256:" + "a" * 64)
        + ", spec_bundle_parts=" + repr(SPEC_BUNDLE_PARTS)
        + ", gate_versions=" + repr(GATE_VERSIONS)
        + ", assets=" + repr(VERIFICATION_REPORT["assets"])
        + ", drivers=[])"
    )
    _write_module(repo_root, "provenance-checker", head + (
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key', component_id=component_id)\n"
        "    return None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key', component_id=component_id)\n"
        "    return " + key_src + "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance', component_id=component_id)\n"
        "    return " + repr(check_result) + "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance', component_id=component_id)\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,"
        " 'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None, 'written_at': None}\n"
    ))

    bundle = {
        "component_id": "comp-foo",
        "spec_bundle_hash": "sha256:" + "a" * 64,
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
    }
    crit_bundle = {
        "component_id": "comp-foo",
        "criterion_id": "AC-FOO-001",
        "covers": "R-FOO-001",
        "criterion_text": "",
        "requirement_text": "",
        "interface": "",
        "glossary": "",
        "dependency_interfaces": {},
        "testing": "",
    }
    _write_module(repo_root, "spec-bundle-assembler", head + (
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble', component_id=component_id, mode=mode)\n"
        "    return " + repr(bundle) + "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion', component_id=component_id)\n"
        "    return " + repr(crit_bundle) + "\n"
    ))

    _write_module(repo_root, "generation-loop", head + (
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',"
        " 'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file', 'missing_asset', 'malformed_layout')\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,"
        " retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False, on_attempt=None):\n"
        "    _log('run_attempts', component_id=component_id, model=model)\n"
        "    return " + repr(LOOP_RESULT) + "\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures', model=model)\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n"
    ))

    record = {
        "attempt_id": "2026-10-25T14:32:01Z-a1b2c3",
        "component_id": "comp-foo",
        "timestamp": "2026-10-25T14:32:01Z",
        "spec_bundle_hash": "sha256:" + "a" * 64,
        "generation": GENERATION_RESULT,
        "verification": VERIFICATION_REPORT,
    }
    _write_module(repo_root, "provenance-tracker", head + (
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record', component_id=component_id)\n"
        "    return " + repr(record) + "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    ))

    _write_module(repo_root, "verifier-orchestrator", head + (
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify', component_id=component_id)\n"
        "    return " + repr(VERIFICATION_REPORT) + "\n"
    ))

    _write_module(repo_root, "license-scanner", head + (
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan', component_id=component_id)\n"
        "    return " + repr(LICENSE_SCAN) + "\n"
        "def gate_version(repo_root):\n"
        "    return " + repr(LICENSE_SCAN["gate_version"]) + "\n"
    ))

    _write_module(repo_root, "secret-scanner", head + (
        "def scan(repo_root):\n"
        "    _log('secret_scan')\n"
        "    return " + repr(secret_scan) + "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    return " + repr(secret_scan) + "\n"
        "def gate_version(repo_root):\n"
        "    return " + repr(secret_scan["gate_version"]) + "\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    ))

    _write_module(repo_root, "provenance-writer", head + (
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance', component_id=component_id)\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance', component_id=component_id)\n"
        "    return None\n"
    ))

    _write_module(repo_root, "spec-reviewer", head + (
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions', component_id=component_id)\n"
        "    return " + repr(contradictions) + "\n"
        "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        "    return {'targets': list(targets), 'criteria_checked': [], 'findings': [], 'gaps': [],"
        " 'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    def judge(term, local_text, glossary_text):\n"
        "        return None\n"
        "    return judge\n"
        "def main(argv=None):\n"
        "    return 0\n"
    ))
    return log


def _argv(repo_root, *extra):
    return ["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root)] + list(extra)


def _calls(log):
    if not log.is_file():
        return []
    return [json.loads(line)["call"] for line in log.read_text().splitlines() if line.strip()]


def test_passed_attempt_text_layout(tmp_path, capsys):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = _setup(repo_root, MISS, [], SECRET_CLEAN)

    code = component_gate_runner.main(_argv(repo_root))
    out = capsys.readouterr().out

    assert code == 0
    assert "run_attempts" in _calls(log)
    assert out.splitlines()[:4] == [
        "comp-foo: passed",
        "attempt 1: passed",
        "license_scan blocked: false",
        "secret_scan flagged: false",
    ]


def test_provenance_hit_text_layout(tmp_path, capsys):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = _setup(repo_root, HIT_FLAGGED, [], SECRET_CLEAN)

    code = component_gate_runner.main(_argv(repo_root))
    out = capsys.readouterr().out

    assert code == 0
    assert "run_attempts" not in _calls(log)
    assert out.splitlines()[:3] == [
        "comp-foo: provenance hit",
        "license_scan blocked: false",
        "secret_scan flagged: true",
    ]


def test_spec_contradiction_text_layout(tmp_path, capsys):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    contradictions = [{"criterion_id": "AC-FOO-001", "missing": "two vs three"}]
    log = _setup(repo_root, MISS, contradictions, SECRET_CLEAN)

    code = component_gate_runner.main(_argv(repo_root))
    out = capsys.readouterr().out

    assert code == 1
    assert "open_contradictions" in _calls(log)
    assert out.splitlines()[:3] == [
        "comp-foo: spec_contradiction",
        "license_scan blocked: null",
        "secret_scan flagged: null",
    ]


def test_json_format_is_one_line(tmp_path, capsys):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _setup(repo_root, MISS, [], SECRET_CLEAN)

    code = component_gate_runner.main(_argv(repo_root, "--format=json"))
    out = capsys.readouterr().out

    assert code == 0
    lines = out.splitlines()
    assert len(lines) == 1
    assert out.rstrip("\n") == lines[0]
    parsed = json.loads(lines[0])
    assert isinstance(parsed, dict)
    assert field(parsed, "component_id") == "comp-foo"