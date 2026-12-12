# hotdocs-criterion: sha256:298100db670d44e061e652df41180d2e28e76b8206d91f18b465bf1bbade43dd
import json
from pathlib import Path

import pytest

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


COMMON_HEADER = (
    "import json\n"
    "\n"
    "def _log(rec):\n"
    "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(json.dumps(rec, default=repr) + '\\n')\n"
    "\n"
    "def _field(value, name):\n"
    "    if isinstance(value, dict):\n"
    "        return value.get(name)\n"
    "    return getattr(value, name, None)\n"
    "\n"
)


def _write_module(repo_root, slug, source, log_path):
    module_name = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    text = "LOG = " + repr(str(log_path)) + "\n" + COMMON_HEADER + source
    (d / (module_name + ".py")).write_text(text, encoding="utf-8")


def _verification_report():
    return {
        "component_id": "comp-foo",
        "criteria": [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"}
        ],
        "requirement_results": {"R-FOO-001": "pass"},
        "interface_drift": False,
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


def _generation_result():
    return {
        "component_id": "comp-foo",
        "spec_bundle_hash": "sha256:k",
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


def _build_repo(tmp_path, reason):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    log_path.write_text("", encoding="utf-8")

    # The committed manifest (testing.md).
    manifest = {
        "spec_bundle_hash": "sha256:old",
        "spec_bundle_parts": {"spec": "sha256:s0", "dependency_code": "sha256:d0"},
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
        "gate_versions": {"verifier": "v@1"},
        "provenance_hit": False,
        "generated_at": "2026-01-01T00:00:00Z",
        "verification_run_id": "foo-attempt-2",
        "verification_report": _verification_report(),
        "license_scan": _license_scan(),
        "secret_scan": _secret_scan(),
        "assets": [],
        "drivers": [],
    }
    gen_foo = repo_root / "gen" / "foo"
    gen_foo.mkdir(parents=True)
    (gen_foo / ".provenance.json").write_text(json.dumps(manifest), encoding="utf-8")
    (gen_foo / "foo.py").write_text("x = 1\n", encoding="utf-8")

    _write_module(
        repo_root,
        "provenance-checker",
        "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:k'\n"
        "        self.spec_bundle_parts = {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}\n"
        "        self.gate_versions = {'verifier': 'v@2'}\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log({'fn': 'current_sealed_key'})\n"
        "    return None\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log({'fn': 'current_provenance_key'})\n"
        "    return _Key()\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log({'fn': 'check_provenance'})\n"
        "    return {'hit': False, 'reason': " + repr(reason) + ", 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'environment_changes': []}\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log({'fn': 'check_sealed_provenance'})\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None,\n"
        "            'written_at': None}\n",
        log_path,
    )

    _write_module(
        repo_root,
        "spec-reviewer",
        "def open_contradictions(component_id, repo_root):\n"
        "    _log({'fn': 'open_contradictions'})\n"
        "    return []\n",
        log_path,
    )

    _write_module(
        repo_root,
        "spec-bundle-assembler",
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log({'fn': 'assemble'})\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:k', 'spec': '',\n"
        "            'interface': '', 'constraints': '', 'dependency_interfaces': {},\n"
        "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
        "            'hint_code': None,\n"
        "            'spec_bundle_parts': {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}}\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log({'fn': 'assemble_criterion'})\n"
        "    return {}\n",
        log_path,
    )

    _write_module(
        repo_root,
        "generation-loop",
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log({'fn': 'make_closures'})\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': ''}\n"
        "    return (test_author, judge)\n"
        "\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None,\n"
        "                 allow_unisolated_exec=False, on_attempt=None):\n"
        "    _log({'fn': 'run_attempts'})\n"
        "    return {\n"
        "        'passed': True,\n"
        "        'stop_reason': 'passed',\n"
        "        'attempts': [{'number': 1, 'outcome': 'passed', 'retry_feedback': [],\n"
        "                      'error_category': None, 'surface_ok': True, 'overall': 'pass',\n"
        "                      'failed_requirements': [], 'transcript_sha256': None,\n"
        "                      'reauthored_tests': []}],\n"
        "        'generation_result': " + repr(_generation_result()) + ",\n"
        "        'verification_report': " + repr(_verification_report()) + ",\n"
        "        'surface_report': {'ok': True, 'findings': []},\n"
        "    }\n",
        log_path,
    )

    _write_module(
        repo_root,
        "verifier-orchestrator",
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log({'fn': 'verify'})\n"
        "    return " + repr(_verification_report()) + "\n",
        log_path,
    )

    _write_module(
        repo_root,
        "license-scanner",
        "def scan(component_id, repo_root):\n"
        "    _log({'fn': 'license_scan'})\n"
        "    return " + repr(_license_scan()) + "\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'license_scanner@4.0.0-no-reference-corpus'\n",
        log_path,
    )

    _write_module(
        repo_root,
        "secret-scanner",
        "def scan(repo_root):\n"
        "    _log({'fn': 'secret_scan'})\n"
        "    return " + repr(_secret_scan()) + "\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'secret_scanner@4.0.0+detect-secrets.1.5.0'\n",
        log_path,
    )

    _write_module(
        repo_root,
        "provenance-writer",
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    gr = _field(inputs, 'generation_result')\n"
        "    _log({'fn': 'write_provenance',\n"
        "          'spec_bundle_hash': _field(gr, 'spec_bundle_hash'),\n"
        "          'gate_versions': _field(inputs, 'gate_versions')})\n"
        "    return None\n"
        "\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log({'fn': 'write_sealed_provenance'})\n"
        "    return None\n",
        log_path,
    )

    _write_module(
        repo_root,
        "provenance-tracker",
        "def write_attempt_record(component_id, generation_result, verification_report,\n"
        "                         spec_bundle_hash, repo_root):\n"
        "    _log({'fn': 'write_attempt_record'})\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-a', 'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': {}, 'verification': None}\n",
        log_path,
    )

    return repo_root, log_path


def _calls(log_path):
    lines = log_path.read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def _count(calls, name):
    return sum(1 for c in calls if c["fn"] == name)


@pytest.mark.parametrize("reason", ["hash formula differs", "gates differ"])
def test_reverifies_committed_code_without_regenerating(tmp_path, reason):
    repo_root, log_path = _build_repo(tmp_path, reason)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    calls = _calls(log_path)
    assert _count(calls, "verify") == 1
    assert _count(calls, "run_attempts") == 0
    assert _count(calls, "assemble") == 0
    writes = [c for c in calls if c["fn"] == "write_provenance"]
    assert len(writes) == 1
    assert writes[0]["spec_bundle_hash"] == "sha256:k"
    assert writes[0]["gate_versions"] == {"verifier": "v@2"}
    assert field(result, "reverified") is True


def test_gate_versions_differ_proceeds_as_a_miss(tmp_path):
    repo_root, log_path = _build_repo(tmp_path, "gate_versions differ")

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    calls = _calls(log_path)
    assert _count(calls, "verify") == 0
    assert _count(calls, "run_attempts") == 1
    assert field(result, "reverified") is False