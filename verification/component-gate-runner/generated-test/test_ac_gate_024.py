# hotdocs-criterion: sha256:ef469f69521547004ff97261950fc1a2b83979ebf9f6a8860c85dc230559f3f8
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


SEALED_HIT = {
    "hit": True,
    "sealed": True,
    "reason": None,
    "verification_report": {"overall": "pass"},
    "license_scan": None,
    "secret_scan": None,
    "owners": ["pipeline-team"],
    "source_hash": "sha256:k",
    "written_at": "2026-11-02T00:00:00Z",
}

SEALED_MISS = {
    "hit": False,
    "sealed": True,
    "reason": "source_hash differs",
    "verification_report": None,
    "license_scan": None,
    "secret_scan": None,
    "owners": None,
    "source_hash": None,
    "written_at": None,
}


def _v(component_id):
    return {
        "component_id": component_id,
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
        "overall": "pass",
    }


L_RESULT = {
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

S_RESULT = {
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

KEY_FIELDS = {
    "spec_bundle_hash": "sha256:h",
    "spec_bundle_parts": {"spec": "sha256:s", "dependency_code": "sha256:d"},
    "gate_versions": {"verifier": "v@1"},
    "assets": [],
    "drivers": [],
    "indirect_code": {},
    "testing_hash": "sha256:e",
}

MISS_CHECK = {
    "hit": False,
    "reason": "no manifest",
    "verification_report": None,
    "license_scan": None,
    "secret_scan": None,
    "environment_changes": [],
    "environment_error": None,
    "code_changes": [],
    "notes": [],
}


def _prelude(log):
    return (
        "import json\n"
        "LOG = " + repr(str(log)) + "\n"
        "def _log(name):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(name + '\\n')\n"
    )


def _write(repo_root, slug, module, source):
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(source)


def _build(repo_root, log, sealed_result):
    pre = _prelude(log)

    _write(repo_root, "provenance-checker", "provenance_checker", pre + (
        "class _SealedKey:\n"
        "    def __init__(self):\n"
        "        self.owners = ['pipeline-team']\n"
        "        self.source_path = 'pipeline/foo/'\n"
        "        self.source_hash = 'sha256:k'\n"
        "        self.verifier_version = 'verifier-orchestrator@2.0.0'\n"
        "class _Key:\n"
        "    def __init__(self, d):\n"
        "        for k, v in d.items():\n"
        "            setattr(self, k, v)\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key')\n"
        "    return _SealedKey()\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key')\n"
        "    return _Key(" + repr(KEY_FIELDS) + ")\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance')\n"
        "    return " + repr(MISS_CHECK) + "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance')\n"
        "    return " + repr(sealed_result) + "\n"
    ))

    _write(repo_root, "spec-bundle-assembler", "spec_bundle_assembler", pre + (
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble')\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:h'}\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion')\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id}\n"
        "def criterion_headers(component_id, repo_root):\n"
        "    _log('criterion_headers')\n"
        "    return {}\n"
    ))

    _write(repo_root, "generation-loop", "generation_loop", pre + (
        "RETRIED_CATEGORIES = ('truncated_response',)\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures')\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
        "    _log('run_attempts')\n"
        "    raise RuntimeError('run_attempts must not be called')\n"
    ))

    _write(repo_root, "provenance-tracker", "provenance_tracker", pre + (
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record')\n"
        "    return {}\n"
    ))

    _write(repo_root, "verifier-orchestrator", "verifier_orchestrator", pre + (
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):\n"
        "    _log('verify')\n"
        "    r = " + repr(_v("comp-foo")) + "\n"
        "    r['component_id'] = component_id\n"
        "    return r\n"
    ))

    _write(repo_root, "license-scanner", "license_scanner", pre + (
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan')\n"
        "    r = " + repr(L_RESULT) + "\n"
        "    r['component_id'] = component_id\n"
        "    return r\n"
        "def gate_version(repo_root):\n"
        "    return 'ls@1'\n"
    ))

    _write(repo_root, "secret-scanner", "secret_scanner", pre + (
        "def scan(repo_root):\n"
        "    _log('secret_scan')\n"
        "    return " + repr(S_RESULT) + "\n"
        "def gate_version(repo_root):\n"
        "    return 'ss@1'\n"
    ))

    _write(repo_root, "provenance-writer", "provenance_writer", pre + (
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance')\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance')\n"
        "    return None\n"
        "def code_files(component_id, repo_root):\n"
        "    return {}\n"
    ))

    _write(repo_root, "spec-reviewer", "spec_reviewer", pre + (
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions')\n"
        "    return []\n"
    ))


def _calls(log):
    if not Path(log).exists():
        return []
    return [line for line in Path(log).read_text().splitlines() if line]


def test_sealed_hit_short_circuits_with_reverify_only(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "hit.log"
    _build(repo_root, log, SEALED_HIT)

    result = component_gate_runner.run_component_gates(
        "comp-foo", repo_root, "m", reverify_only=True
    )

    assert field(result, "provenance_hit") is True
    assert field(result, "blocked") is False
    assert field(result, "verification") == {"overall": "pass"}

    calls = _calls(log)
    assert "check_sealed_provenance" in calls
    for name in ("verify", "make_closures", "license_scan", "secret_scan",
                 "write_sealed_provenance"):
        assert name not in calls, (name, calls)


def test_sealed_miss_with_reverify_only_runs_sealed_steps(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "miss.log"
    _build(repo_root, log, SEALED_MISS)

    component_gate_runner.run_component_gates(
        "comp-foo", repo_root, "m", reverify_only=True
    )

    calls = _calls(log)
    assert calls.count("verify") == 1, calls
    assert calls.count("write_sealed_provenance") == 1, calls


def test_sealed_hit_without_reverify_only_runs_sealed_steps(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "plain.log"
    _build(repo_root, log, SEALED_HIT)

    component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    calls = _calls(log)
    assert calls.count("verify") == 1, calls
    assert calls.count("write_sealed_provenance") == 1, calls