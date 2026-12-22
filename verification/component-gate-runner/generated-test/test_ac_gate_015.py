# hotdocs-criterion: sha256:6a66733a0db5e8c7b144a83e13060a96961d943ac162b88c4a4ec21460b7861e
import json
from pathlib import Path

import component_gate_runner


CONTRA = [{"criterion_id": "AC-FOO-001", "missing": "two vs three"}]


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _header(log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "def _log(fn, **kw):\n"
        "    with open(LOG, 'a') as fh:\n"
        "        fh.write(json.dumps({'fn': fn, 'args': {k: repr(v) for k, v in kw.items()}}) + '\\n')\n"
    )


def _write(repo_root, slug, source):
    module = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(source)


GATE_VERSIONS = {
    "compiler": "criterion-compiler@1.0.0",
    "generated_test": "generated_test@1.0.0",
    "verifier": "verifier-orchestrator@2.0.0",
    "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
    "secret_scanner": "secret_scanner@0.0.0",
    "generator": "generator@3.0.0+v11",
}
PARTS = {"spec": "sha256:aa", "dependency_code": "sha256:bb"}

VERIFICATION = {
    "component_id": "comp-foo",
    "criteria": [{"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"}],
    "requirement_results": {"R-FOO-001": "pass"},
    "interface_drift": False,
    "interface_drift_findings": [],
    "mutation_score": 0.9,
    "mutation_error": None,
    "mutation_threshold": 0.8,
    "mutation_mutants": 10,
    "mutation_killed": 9,
    "mutation_survivors": [],
    "assets": [],
    "drivers": [],
    "overall": "pass",
}

GENERATION = {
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

LICENSE = {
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

SECRET = {
    "scope": "full",
    "gate_version": "secret_scanner@0.0.0",
    "flagged": False,
    "matches": [],
    "allowed": [],
    "digests": [],
    "unused_allowlist_entries": [],
    "notified": False,
    "notification_delivery_error": None,
    "cache_hit": False,
}

ATTEMPT = {
    "number": 1, "outcome": "passed", "retry_feedback": [],
    "error_category": None, "surface_ok": True, "overall": "pass",
    "failed_requirements": [], "transcript_sha256": None,
    "reauthored_tests": [],
}


def build_repo(repo_root, reviewer_mode):
    repo_root.mkdir(parents=True, exist_ok=True)
    log = repo_root.parent / (repo_root.name + "-calls.log")
    h = _header(log)

    comp_dir = repo_root / "specs" / "components" / "foo"
    comp_dir.mkdir(parents=True, exist_ok=True)
    (comp_dir / "component.md").write_text(
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n\n# Foo\n\n## Purpose\n\nFoo.\n"
    )

    _write(repo_root, "provenance-checker", h + (
        "class ProvenanceKey:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:abc'\n"
        "        self.spec_bundle_parts = " + repr(PARTS) + "\n"
        "        self.gate_versions = " + repr(GATE_VERSIONS) + "\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key', component_id=component_id)\n"
        "    return None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key', component_id=component_id)\n"
        "    return ProvenanceKey()\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance', component_id=component_id)\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'environment_changes': []}\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance', component_id=component_id)\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None, 'written_at': None}\n"
    ))

    if reviewer_mode == "raise":
        body = "    raise RuntimeError('x')\n"
    else:
        body = "    return " + repr(CONTRA) + "\n"
    _write(repo_root, "spec-reviewer", h + (
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions', component_id=component_id, repo_root=str(repo_root))\n"
        + body
    ))

    _write(repo_root, "spec-bundle-assembler", h + (
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble', component_id=component_id, mode=mode)\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:abc', 'spec': '',\n"
        "            'interface': '', 'constraints': '', 'dependency_interfaces': {},\n"
        "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
        "            'hint_code': None, 'spec_bundle_parts': " + repr(PARTS) + "}\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion', component_id=component_id)\n"
        "    return {}\n"
    ))

    _write(repo_root, "generation-loop", h + (
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
        "    _log('run_attempts', component_id=component_id, model=model)\n"
        "    return {'passed': True, 'stop_reason': 'passed', 'attempts': [" + repr(ATTEMPT) + "],\n"
        "            'generation_result': " + repr(GENERATION) + ",\n"
        "            'verification_report': " + repr(VERIFICATION) + ",\n"
        "            'surface_report': {'ok': True, 'findings': []}}\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures', model=model)\n"
        "    return (lambda b: {'model_call_error': None, 'file': None}, lambda b: {'result': 'pass'})\n"
        "RETRIED_CATEGORIES = ('truncated_response',)\n"
    ))

    _write(repo_root, "provenance-tracker", h + (
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record', component_id=component_id)\n"
        "    return {'attempt_id': 'a', 'component_id': component_id, 'timestamp': '2026-01-01T00:00:00Z',\n"
        "            'spec_bundle_hash': spec_bundle_hash, 'generation': {}, 'verification': None}\n"
    ))

    _write(repo_root, "verifier-orchestrator", h + (
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify', component_id=component_id)\n"
        "    return " + repr(VERIFICATION) + "\n"
    ))

    _write(repo_root, "license-scanner", h + (
        "def scan(component_id, repo_root):\n"
        "    _log('license.scan', component_id=component_id)\n"
        "    return " + repr(LICENSE) + "\n"
        "def gate_version(repo_root):\n"
        "    return 'license_scanner@4.0.0-no-reference-corpus'\n"
    ))

    _write(repo_root, "secret-scanner", h + (
        "def scan(repo_root):\n"
        "    _log('secret.scan')\n"
        "    return " + repr(SECRET) + "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    return " + repr(SECRET) + "\n"
        "def gate_version(repo_root):\n"
        "    return 'secret_scanner@0.0.0'\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    ))

    _write(repo_root, "provenance-writer", h + (
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance', component_id=component_id)\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance', component_id=component_id)\n"
        "    return None\n"
    ))
    return log


def read_calls(log):
    if not log.exists():
        return []
    return [json.loads(line)["fn"] for line in log.read_text().splitlines() if line.strip()]


FORBIDDEN = {
    "assemble", "run_attempts", "make_closures", "verify",
    "license.scan", "secret.scan", "write_provenance", "write_attempt_record",
    "write_sealed_provenance",
}


def test_blocked_on_contradiction(tmp_path):
    repo_root = tmp_path / "r1"
    log = build_repo(repo_root, "list")
    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    assert field(result, "blocked") is True
    assert field(result, "block_reason") == "spec_contradiction"
    assert field(result, "contradictions") == CONTRA

    calls = read_calls(log)
    assert "open_contradictions" in calls
    assert calls.index("check_provenance") < calls.index("open_contradictions")
    for name in FORBIDDEN:
        assert name not in calls, (name, calls)


def test_main_prints_contradiction(tmp_path, capsys):
    repo_root = tmp_path / "r2"
    log = build_repo(repo_root, "list")
    code = component_gate_runner.main(
        ["generate", "comp-foo", "--model=m", "--repo-root", str(repo_root)]
    )
    out = capsys.readouterr()
    text = out.out + out.err
    assert code == 1
    assert "spec_contradiction" in text
    assert "AC-FOO-001: contradiction: two vs three" in text
    calls = read_calls(log)
    for name in FORBIDDEN:
        assert name not in calls, (name, calls)


def test_allow_gaps_goes_on(tmp_path):
    repo_root = tmp_path / "r3"
    log = build_repo(repo_root, "list")
    result = component_gate_runner.run_component_gates(
        "comp-foo", repo_root, "m", allow_gaps=True
    )
    calls = read_calls(log)
    assert calls.count("run_attempts") == 1
    assert "open_contradictions" in calls
    assert field(result, "contradictions") == CONTRA


def test_raising_reviewer_goes_on(tmp_path):
    repo_root = tmp_path / "r4"
    log = build_repo(repo_root, "raise")
    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")
    calls = read_calls(log)
    assert "open_contradictions" in calls
    assert calls.count("run_attempts") == 1
    assert field(result, "contradictions") == []