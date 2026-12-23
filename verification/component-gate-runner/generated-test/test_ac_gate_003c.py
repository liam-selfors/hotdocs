# hotdocs-criterion: sha256:d06b71a7634b16733d3c02922edbc718ab1988fd7818bb16227762ced5614141
import json
from pathlib import Path

import component_gate_runner


SLUG = "foo"
COMPONENT_ID = "comp-foo"

MODEL_CALL_ERROR = {"category": "timeout", "message": "t"}

ATTEMPTS = [
    {
        "number": 1,
        "outcome": "generation_failed",
        "retry_feedback": [],
        "error_category": "timeout",
        "surface_ok": None,
        "overall": None,
        "failed_requirements": [],
        "transcript_sha256": None,
        "reauthored_tests": [],
    }
]

GENERATION_RESULT = {
    "component_id": COMPONENT_ID,
    "spec_bundle_hash": "sha256:abc",
    "model": "m",
    "prompt_version": "v1",
    "cache_hit": False,
    "files": {},
    "model_call_error": MODEL_CALL_ERROR,
    "refused": None,
    "retry_feedback": None,
    "mode": "single",
    "transcript_sha256": None,
    "turns": 1,
    "tool_calls": 0,
    "isolation": None,
}

LOOP_RESULT = {
    "passed": False,
    "stop_reason": "not_retried",
    "attempts": ATTEMPTS,
    "generation_result": GENERATION_RESULT,
    "verification_report": None,
    "surface_report": None,
}

LICENSE_RESULT = {
    "component_id": COMPONENT_ID,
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

SECRET_RESULT = {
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

MISS_RESULT = {
    "hit": False,
    "reason": "no manifest",
    "verification_report": None,
    "license_scan": None,
    "secret_scan": None,
    "environment_changes": [],
    "environment_error": None,
    "code_changes": [],
}

SPEC_BUNDLE_PARTS = {"spec": "sha256:s", "dependency_code": "sha256:d"}
GATE_VERSIONS = {
    "compiler": "criterion-compiler@1.0.0",
    "generated_test": "generated_test@1.0.0",
    "verifier": "verifier-orchestrator@5.0.0",
    "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
    "secret_scanner": "secret_scanner@4.0.0+detect-secrets.1.5.0",
    "generator": "generator@3.0.0+v11",
}

VERIFICATION_REPORT = {
    "component_id": COMPONENT_ID,
    "criteria": [],
    "requirement_results": {},
    "interface_drift": False,
    "interface_drift_findings": [],
    "mutation_score": None,
    "mutation_error": None,
    "mutation_threshold": None,
    "mutation_mutants": None,
    "mutation_killed": None,
    "mutation_survivors": [],
    "assets": [],
    "drivers": [],
    "overall": "pass",
}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _prelude(log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "def _log(name):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(name + '\\n')\n"
        "\n"
    )


def _write_fake(repo_root, slug, source):
    module = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(source)


def _write_fixture(repo_root):
    comp = repo_root / "specs" / "components" / SLUG
    (comp / "requirements").mkdir(parents=True)
    (comp / "acceptance").mkdir(parents=True)
    (comp / "interface").mkdir(parents=True)
    (comp / "component.md").write_text(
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
        "Foo does things.\n"
    )
    (comp / "requirements" / "R-FOO-001.md").write_text(
        "# R-FOO-001\n\n**R-FOO-001** — foo MUST work.\n"
    )
    (comp / "acceptance" / "AC-FOO-001.md").write_text(
        "# AC-FOO-001\n\n"
        "Covers: R-FOO-001\n"
        "Kind: generated-test\n\n"
        "```gherkin\n"
        "Given foo\n"
        "When it runs\n"
        "Then it works\n"
        "```\n"
    )


def _write_fakes(repo_root, log_path):
    pre = _prelude(log_path)

    _write_fake(repo_root, "provenance-checker", pre + (
        "class ProvenanceKey:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:abc'\n"
        "        self.spec_bundle_parts = " + repr(SPEC_BUNDLE_PARTS) + "\n"
        "        self.gate_versions = " + repr(GATE_VERSIONS) + "\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key')\n"
        "    return None\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key')\n"
        "    return ProvenanceKey()\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance')\n"
        "    return " + repr(MISS_RESULT) + "\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance')\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed',\n"
        "            'verification_report': None, 'license_scan': None, 'secret_scan': None,\n"
        "            'owners': None, 'source_hash': None, 'written_at': None}\n"
    ))

    _write_fake(repo_root, "spec-bundle-assembler", pre + (
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble')\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:abc',\n"
        "            'spec': '', 'interface': '', 'constraints': '',\n"
        "            'dependency_interfaces': {}, 'dependency_context': {},\n"
        "            'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
        "            'hint_code': None, 'spec_bundle_parts': " + repr(SPEC_BUNDLE_PARTS) + "}\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion')\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id}\n"
    ))

    _write_fake(repo_root, "generation-loop", pre + (
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None,\n"
        "                 allow_unisolated_exec=False, on_attempt=None):\n"
        "    _log('run_attempts')\n"
        "    return " + repr(LOOP_RESULT) + "\n"
        "\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures')\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n"
    ))

    _write_fake(repo_root, "provenance-tracker", pre + (
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record')\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-a', 'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': {}, 'verification': None}\n"
    ))

    _write_fake(repo_root, "verifier-orchestrator", pre + (
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify')\n"
        "    return " + repr(VERIFICATION_REPORT) + "\n"
    ))

    _write_fake(repo_root, "license-scanner", pre + (
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan')\n"
        "    return " + repr(LICENSE_RESULT) + "\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return " + repr(LICENSE_RESULT["gate_version"]) + "\n"
    ))

    _write_fake(repo_root, "secret-scanner", pre + (
        "def scan(repo_root):\n"
        "    _log('secret_scan')\n"
        "    return " + repr(SECRET_RESULT) + "\n"
        "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    _log('scan_files')\n"
        "    return " + repr(SECRET_RESULT) + "\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return " + repr(SECRET_RESULT["gate_version"]) + "\n"
        "\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    ))

    _write_fake(repo_root, "provenance-writer", pre + (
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
    ))

    _write_fake(repo_root, "spec-reviewer", pre + (
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions')\n"
        "    return []\n"
    ))


def test_ac_gate_003c_model_call_error_blocks_with_loop_error(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _write_fixture(repo_root)
    _write_fakes(repo_root, log_path)

    result = component_gate_runner.run_component_gates(COMPONENT_ID, repo_root, "m")

    assert field(result, "blocked") is True
    assert field(result, "block_reason") == "model_call_error"
    assert field(result, "model_call_error") == MODEL_CALL_ERROR
    assert field(result, "verification") is None

    # The loop's attempts list comes back unchanged, and the loop ran once.
    assert field(result, "attempts") == ATTEMPTS
    calls = log_path.read_text().splitlines() if log_path.exists() else []
    assert calls.count("run_attempts") == 1