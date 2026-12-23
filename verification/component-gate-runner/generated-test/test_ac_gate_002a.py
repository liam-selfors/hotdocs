# hotdocs-criterion: sha256:2e25090fd7d1a44554ee59107a24e83743f040bf60ac407164db239058dca342
"""AC-GATE-002a: on a provenance miss, run_component_gates calls
spec-bundle-assembler's cold-mode assemble, then generation-loop's
run_attempts once with that bundle and its own arguments unchanged."""

import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


_LOG_HELPER = (
    "import json\n"
    "\n"
    "def _log(rec):\n"
    "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(json.dumps(rec) + '\\n')\n"
    "\n"
)


_VERIFICATION_REPORT_SRC = (
    "def _report(component_id):\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'criteria': [{'id': 'AC-FOO-002', 'covers': 'R-FOO-002', 'kind': 'generated-test', 'result': 'pass'}],\n"
    "        'requirement_results': {'R-FOO-002': 'pass'},\n"
    "        'interface_drift': False,\n"
    "        'interface_drift_findings': [],\n"
    "        'mutation_score': 0.92,\n"
    "        'mutation_error': None,\n"
    "        'mutation_threshold': 0.8,\n"
    "        'mutation_mutants': 25,\n"
    "        'mutation_killed': 23,\n"
    "        'mutation_survivors': [],\n"
    "        'assets': [],\n"
    "        'drivers': [],\n"
    "        'overall': 'pass',\n"
    "    }\n"
    "\n"
)


_PROVENANCE_CHECKER = (
    "class _Key:\n"
    "    def __init__(self):\n"
    "        self.spec_bundle_hash = 'sha256:' + 'a' * 64\n"
    "        self.spec_bundle_parts = {'spec': 'sha256:' + 'b' * 64, 'dependency_code': 'sha256:' + 'c' * 64}\n"
    "        self.gate_versions = {\n"
    "            'compiler': 'criterion-compiler@1.0.0',\n"
    "            'generated_test': 'generated_test@1.0.0',\n"
    "            'verifier': 'verifier-orchestrator@2.0.0',\n"
    "            'license_scanner': 'license_scanner@4.0.0-no-reference-corpus',\n"
    "            'secret_scanner': 'secret_scanner@0.0.0',\n"
    "            'generator': 'generator@3.0.0+v11',\n"
    "        }\n"
    "        self.assets = [{'kind': 'python', 'path': '.', 'definition_sha256': None,\n"
    "                        'adapter_sha256': 'sha256:' + 'd' * 64, 'versions': {'python': '3.12.4'},\n"
    "                        'lockfile_sha256': None}]\n"
    "        self.drivers = []\n"
    "\n"
    "def current_sealed_key(component_id, repo_root):\n"
    "    _log({'fn': 'current_sealed_key', 'component_id': component_id})\n"
    "    return None\n"
    "\n"
    "def current_provenance_key(component_id, repo_root):\n"
    "    _log({'fn': 'current_provenance_key', 'component_id': component_id})\n"
    "    return _Key()\n"
    "\n"
    "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
    "    _log({'fn': 'check_provenance', 'component_id': component_id})\n"
    "    return {\n"
    "        'hit': False,\n"
    "        'reason': 'no manifest',\n"
    "        'verification_report': None,\n"
    "        'license_scan': None,\n"
    "        'secret_scan': None,\n"
    "        'environment_changes': [],\n"
    "        'environment_error': None,\n"
    "        'code_changes': [],\n"
    "    }\n"
    "\n"
    "def check_sealed_provenance(component_id, repo_root):\n"
    "    _log({'fn': 'check_sealed_provenance', 'component_id': component_id})\n"
    "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
    "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None,\n"
    "            'written_at': None}\n"
)


_SPEC_BUNDLE_ASSEMBLER = (
    "class PreconditionFailure(Exception):\n"
    "    pass\n"
    "\n"
    "def assemble(component_id, repo_root, mode='cold'):\n"
    "    bundle = {\n"
    "        'component_id': component_id,\n"
    "        'spec_bundle_hash': 'sha256:' + 'e' * 64,\n"
    "        'spec': 'spec text',\n"
    "        'interface': 'interface text',\n"
    "        'constraints': '',\n"
    "        'dependency_interfaces': {},\n"
    "        'dependency_context': {},\n"
    "        'dependency_usage': {},\n"
    "        'vars': {},\n"
    "        'glossary': '',\n"
    "        'hint_code': None,\n"
    "        'spec_bundle_parts': {'spec': 'sha256:' + 'b' * 64, 'dependency_code': 'sha256:' + 'c' * 64},\n"
    "        'marker': 'assembled-bundle-marker',\n"
    "    }\n"
    "    _log({'fn': 'assemble', 'component_id': component_id, 'mode': mode,\n"
    "          'bundle_id': id(bundle)})\n"
    "    return bundle\n"
    "\n"
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    _log({'fn': 'assemble_criterion', 'component_id': component_id})\n"
    "    raise PreconditionFailure('not expected in this test')\n"
)


_GENERATION_LOOP = (
    "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
    "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
    "                      'missing_asset', 'malformed_layout')\n"
    "\n"
    "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
    "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
    "                 on_attempt=None):\n"
    "    marker = bundle.get('marker') if isinstance(bundle, dict) else getattr(bundle, 'marker', None)\n"
    "    _log({\n"
    "        'fn': 'run_attempts',\n"
    "        'component_id': component_id,\n"
    "        'bundle_id': id(bundle),\n"
    "        'bundle_marker': marker,\n"
    "        'repo_root': str(repo_root),\n"
    "        'repo_root_type': type(repo_root).__name__,\n"
    "        'model': model,\n"
    "        'mode': mode,\n"
    "        'max_attempts': max_attempts,\n"
    "        'retry_feedback': retry_feedback,\n"
    "        'seed': seed,\n"
    "        'llm_backend_id': id(llm_backend),\n"
    "        'allow_unisolated_exec': allow_unisolated_exec,\n"
    "        'on_attempt_callable': callable(on_attempt),\n"
    "    })\n"
    "    generation_result = {\n"
    "        'component_id': component_id,\n"
    "        'spec_bundle_hash': 'sha256:' + 'e' * 64,\n"
    "        'model': model,\n"
    "        'prompt_version': 'v12',\n"
    "        'cache_hit': False,\n"
    "        'files': {'foo.py': 'def f():\\n    return 1\\n'},\n"
    "        'model_call_error': None,\n"
    "        'refused': None,\n"
    "        'retry_feedback': retry_feedback,\n"
    "        'mode': mode,\n"
    "        'transcript_sha256': None,\n"
    "        'turns': 1,\n"
    "        'tool_calls': 0,\n"
    "        'isolation': None,\n"
    "    }\n"
    "    return {\n"
    "        'passed': True,\n"
    "        'stop_reason': 'passed',\n"
    "        'attempts': [{'number': 1, 'outcome': 'passed', 'retry_feedback': list(retry_feedback or []),\n"
    "                      'error_category': None, 'surface_ok': True, 'overall': 'pass',\n"
    "                      'failed_requirements': [], 'transcript_sha256': None,\n"
    "                      'reauthored_tests': []}],\n"
    "        'generation_result': generation_result,\n"
    "        'verification_report': _report(component_id),\n"
    "        'surface_report': {'ok': True, 'findings': []},\n"
    "    }\n"
    "\n"
    "def make_closures(model, seed, repo_root, llm_backend=None):\n"
    "    _log({'fn': 'make_closures', 'model': model})\n"
    "    def test_author(bundle):\n"
    "        return {'model_call_error': None, 'file': None}\n"
    "    def judge(bundle):\n"
    "        return {'result': 'pass', 'rationale': None}\n"
    "    return (test_author, judge)\n"
)


_PROVENANCE_TRACKER = (
    "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
    "    _log({'fn': 'write_attempt_record', 'component_id': component_id})\n"
    "    return {'attempt_id': '2026-01-01T00:00:00Z-000000', 'component_id': component_id,\n"
    "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
    "            'generation': {}, 'verification': None}\n"
    "\n"
    "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
    "                    rerun_on_env_drift=False, rerun=None):\n"
    "    _log({'fn': 'check_readiness'})\n"
    "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
    "            'secret_scan': None, 'not_ready_reasons': []}\n"
    "\n"
    "def last_requirement_failures(component_id, repo_root):\n"
    "    _log({'fn': 'last_requirement_failures'})\n"
    "    return []\n"
)


_VERIFIER_ORCHESTRATOR = (
    "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
    "DEFAULT_TEST_TIMEOUT = 300.0\n"
    "\n"
    "def verify(component_id, repo_root, judge=None, test_author=None):\n"
    "    _log({'fn': 'verify', 'component_id': component_id})\n"
    "    return _report(component_id)\n"
)


_LICENSE_SCANNER = (
    "def scan(component_id, repo_root):\n"
    "    _log({'fn': 'license_scan', 'component_id': component_id})\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'gate_version': 'license_scanner@4.0.0-no-reference-corpus',\n"
    "        'evaluated': False,\n"
    "        'reason': 'no-reference-corpus',\n"
    "        'similarity_score': None,\n"
    "        'block_threshold': None,\n"
    "        'blocked': False,\n"
    "        'matches': [],\n"
    "        'notified': False,\n"
    "        'notification_delivery_error': None,\n"
    "        'cache_hit': False,\n"
    "    }\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return 'license_scanner@4.0.0-no-reference-corpus'\n"
)


_SECRET_SCANNER = (
    "def scan(repo_root):\n"
    "    _log({'fn': 'secret_scan'})\n"
    "    return {\n"
    "        'scope': 'full',\n"
    "        'gate_version': 'secret_scanner@4.0.0+detect-secrets.1.5.0',\n"
    "        'flagged': False,\n"
    "        'matches': [],\n"
    "        'allowed': [],\n"
    "        'digests': [],\n"
    "        'unused_allowlist_entries': [],\n"
    "        'notified': False,\n"
    "        'notification_delivery_error': None,\n"
    "        'cache_hit': False,\n"
    "    }\n"
    "\n"
    "def scan_files(paths, repo_root=None):\n"
    "    _log({'fn': 'secret_scan_files'})\n"
    "    return scan(repo_root)\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return 'secret_scanner@4.0.0+detect-secrets.1.5.0'\n"
    "\n"
    "def propose(repo_root):\n"
    "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
)


_PROVENANCE_WRITER = (
    "class MissingInputError(Exception):\n"
    "    pass\n"
    "\n"
    "class InvalidSealedInputError(Exception):\n"
    "    pass\n"
    "\n"
    "def write_provenance(component_id, inputs, repo_root):\n"
    "    _log({'fn': 'write_provenance', 'component_id': component_id})\n"
    "    return None\n"
    "\n"
    "def write_sealed_provenance(component_id, inputs, repo_root):\n"
    "    _log({'fn': 'write_sealed_provenance', 'component_id': component_id})\n"
    "    return None\n"
    "\n"
    "def code_files(component_id, repo_root):\n"
    "    _log({'fn': 'code_files', 'component_id': component_id})\n"
    "    return {}\n"
)


_SPEC_REVIEWER = (
    "def open_contradictions(component_id, repo_root):\n"
    "    _log({'fn': 'open_contradictions', 'component_id': component_id})\n"
    "    return []\n"
    "\n"
    "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
    "    _log({'fn': 'check'})\n"
    "    return {'targets': list(targets), 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
    "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
    "\n"
    "def glossary_judge(model, llm_backend=None):\n"
    "    def judge(term, local_text, glossary_text):\n"
    "        return None\n"
    "    return judge\n"
    "\n"
    "def main(argv=None):\n"
    "    return 0\n"
)


class _SentinelBackend:
    def __call__(self, prompt, model, **params):
        raise AssertionError("the sentinel backend must never be called in this test")


def _write_fake(repo_root, slug, body, log_path, extra=""):
    module_name = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    source = "LOG = " + repr(str(log_path)) + "\n" + _LOG_HELPER + extra + body
    (d / (module_name + ".py")).write_text(source, encoding="utf-8")


def _write_fixture_spec(repo_root):
    comp = repo_root / "specs" / "components" / "foo"
    (comp / "requirements").mkdir(parents=True, exist_ok=True)
    (comp / "acceptance").mkdir(parents=True, exist_ok=True)
    (comp / "component.md").write_text(
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "sealed: true\n"
        "source_path: legacy/foo/\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A fixture component.\n",
        encoding="utf-8",
    )
    (comp / "requirements" / "R-FOO-002.md").write_text(
        "# R-FOO-002\n\n**R-FOO-002** — Foo MUST return one.\n", encoding="utf-8"
    )
    (comp / "acceptance" / "AC-FOO-002.md").write_text(
        "# AC-FOO-002\n"
        "\n"
        "Covers: R-FOO-002\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given foo\n"
        "When f is called\n"
        "Then it returns 1\n"
        "```\n",
        encoding="utf-8",
    )


def _read_log(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_ac_gate_002a_miss_calls_cold_assemble_then_run_attempts(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"

    _write_fixture_spec(repo_root)
    _write_fake(repo_root, "provenance-checker", _PROVENANCE_CHECKER, log_path)
    _write_fake(repo_root, "spec-bundle-assembler", _SPEC_BUNDLE_ASSEMBLER, log_path)
    _write_fake(repo_root, "generation-loop", _GENERATION_LOOP, log_path, _VERIFICATION_REPORT_SRC)
    _write_fake(repo_root, "provenance-tracker", _PROVENANCE_TRACKER, log_path)
    _write_fake(repo_root, "verifier-orchestrator", _VERIFIER_ORCHESTRATOR, log_path, _VERIFICATION_REPORT_SRC)
    _write_fake(repo_root, "license-scanner", _LICENSE_SCANNER, log_path)
    _write_fake(repo_root, "secret-scanner", _SECRET_SCANNER, log_path)
    _write_fake(repo_root, "provenance-writer", _PROVENANCE_WRITER, log_path)
    _write_fake(repo_root, "spec-reviewer", _SPEC_REVIEWER, log_path)

    sentinel = _SentinelBackend()

    result = component_gate_runner.run_component_gates(
        "comp-foo",
        repo_root,
        "m",
        seed=3,
        llm_backend=sentinel,
        retry_feedback=["R-FOO-002"],
        max_attempts=2,
        mode="agentic",
        allow_unisolated_exec=True,
    )
    assert result is not None

    calls = _read_log(log_path)
    names = [c["fn"] for c in calls]

    assert "assemble" in names, names
    assert "run_attempts" in names, names
    assert names.count("run_attempts") == 1, names
    assemble_idx = names.index("assemble")
    run_idx = names.index("run_attempts")
    assert assemble_idx < run_idx, names

    assemble_call = calls[assemble_idx]
    assert assemble_call["component_id"] == "comp-foo"
    assert assemble_call["mode"] == "cold"

    ra = calls[run_idx]
    assert ra["component_id"] == "comp-foo"
    assert ra["bundle_marker"] == "assembled-bundle-marker"
    assert ra["bundle_id"] == assemble_call["bundle_id"]
    assert ra["repo_root"] == str(repo_root)
    assert ra["repo_root_type"] == type(repo_root).__name__
    assert ra["model"] == "m"
    assert ra["mode"] == "agentic"
    assert ra["max_attempts"] == 2
    assert ra["retry_feedback"] == ["R-FOO-002"]
    assert ra["seed"] == 3
    assert ra["llm_backend_id"] == id(sentinel)
    assert ra["allow_unisolated_exec"] is True
    assert ra["on_attempt_callable"] is True