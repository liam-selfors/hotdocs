# hotdocs-criterion: sha256:fd6b80eb08b85f452f54ccedaefd22027c0b8685530579438dfbc66c716133bd
import json
from pathlib import Path

import pytest

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


TOML_VALID = "[generate]\nmax_attempts = 5\nmode = \"agentic\"\n"
TOML_BAD_MODE = "[generate]\nmode = \"turbo\"\n"


def _prelude(log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "def _log(name, **kw):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps({'call': name, 'args': kw}, default=repr) + '\\n')\n"
        "\n"
    )


VERIFICATION_REPORT_SRC = (
    "def _report(component_id):\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'criteria': [{'id': 'AC-FOO-001', 'covers': 'R-FOO-001', 'kind': 'compiled', 'result': 'pass'}],\n"
    "        'requirement_results': {'R-FOO-001': 'pass'},\n"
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

LICENSE_SRC = (
    "def _license(component_id):\n"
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
)

SECRET_SRC = (
    "def _secret():\n"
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
)

PROVENANCE_CHECKER_SRC = (
    "class ProvenanceKey:\n"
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
    "    _log('current_sealed_key', component_id=component_id)\n"
    "    return None\n"
    "\n"
    "def current_provenance_key(component_id, repo_root):\n"
    "    _log('current_provenance_key', component_id=component_id)\n"
    "    return ProvenanceKey()\n"
    "\n"
    "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
    "    _log('check_provenance', component_id=component_id)\n"
    "    return {\n"
    "        'hit': False,\n"
    "        'reason': 'no manifest',\n"
    "        'verification_report': None,\n"
    "        'license_scan': None,\n"
    "        'secret_scan': None,\n"
    "        'environment_changes': [],\n"
    "        'environment_error': None,\n"
    "        'code_changes': [],\n"
    "        'notes': [],\n"
    "    }\n"
    "\n"
    "def check_sealed_provenance(component_id, repo_root):\n"
    "    _log('check_sealed_provenance', component_id=component_id)\n"
    "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
    "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None,\n"
    "            'written_at': None}\n"
    "\n"
    "def main(argv=None):\n"
    "    return 0\n"
)

SPEC_BUNDLE_ASSEMBLER_SRC = (
    "class PreconditionFailure(Exception):\n"
    "    pass\n"
    "\n"
    "def assemble(component_id, repo_root, mode='cold'):\n"
    "    _log('assemble', component_id=component_id, mode=mode)\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'spec_bundle_hash': 'sha256:' + 'a' * 64,\n"
    "        'spec': 'spec',\n"
    "        'interface': 'interface',\n"
    "        'constraints': '',\n"
    "        'dependency_interfaces': {},\n"
    "        'dependency_context': {},\n"
    "        'dependency_usage': {},\n"
    "        'vars': {},\n"
    "        'glossary': '',\n"
    "        'hint_code': None,\n"
    "        'spec_bundle_parts': {'spec': 'sha256:' + 'b' * 64, 'dependency_code': 'sha256:' + 'c' * 64},\n"
    "    }\n"
    "\n"
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    _log('assemble_criterion', component_id=component_id, criterion_id=criterion_id)\n"
    "    return {\n"
    "        'component_id': component_id, 'criterion_id': criterion_id, 'covers': 'R-FOO-001',\n"
    "        'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
    "        'dependency_interfaces': {}, 'testing': '', 'fixtures': {},\n"
    "    }\n"
    "\n"
    "def main(argv=None):\n"
    "    return 0\n"
)

GENERATION_LOOP_SRC = (
    "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
    "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
    "                      'missing_asset', 'malformed_layout')\n"
    "\n"
    "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
    "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
    "                 on_attempt=None):\n"
    "    _log('run_attempts', component_id=component_id, model=model, mode=mode,\n"
    "         max_attempts=max_attempts, max_attempts_type=type(max_attempts).__name__)\n"
    "    generation_result = {\n"
    "        'component_id': component_id,\n"
    "        'spec_bundle_hash': 'sha256:' + 'a' * 64,\n"
    "        'model': model,\n"
    "        'prompt_version': 'v12',\n"
    "        'cache_hit': False,\n"
    "        'files': {'foo.py': 'X = 1\\n'},\n"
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
    "        'attempts': [{'number': 1, 'outcome': 'passed', 'retry_feedback': [],\n"
    "                      'error_category': None, 'surface_ok': True, 'overall': 'pass',\n"
    "                      'failed_requirements': [], 'transcript_sha256': None,\n"
    "                      'reauthored_tests': []}],\n"
    "        'generation_result': generation_result,\n"
    "        'verification_report': _report(component_id),\n"
    "        'surface_report': {'ok': True, 'findings': []},\n"
    "    }\n"
    "\n"
    "def make_closures(model, seed, repo_root, llm_backend=None):\n"
    "    _log('make_closures', model=model, seed=seed)\n"
    "    def test_author(bundle):\n"
    "        return {'model_call_error': None, 'file': None}\n"
    "    def judge(bundle):\n"
    "        return {'result': 'pass', 'rationale': None}\n"
    "    return (test_author, judge)\n"
)

PROVENANCE_TRACKER_SRC = (
    "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
    "    _log('write_attempt_record', component_id=component_id)\n"
    "    return {\n"
    "        'attempt_id': '2026-10-25T14:32:01Z-a1b2c3',\n"
    "        'component_id': component_id,\n"
    "        'timestamp': '2026-10-25T14:32:01Z',\n"
    "        'spec_bundle_hash': spec_bundle_hash,\n"
    "        'generation': {},\n"
    "        'verification': None,\n"
    "    }\n"
    "\n"
    "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
    "                    rerun_on_env_drift=False, rerun=None):\n"
    "    _log('check_readiness')\n"
    "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
    "            'secret_scan': None, 'not_ready_reasons': []}\n"
    "\n"
    "def last_requirement_failures(component_id, repo_root):\n"
    "    _log('last_requirement_failures', component_id=component_id)\n"
    "    return []\n"
    "\n"
    "def main(argv=None):\n"
    "    return 0\n"
)

VERIFIER_SRC = (
    "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
    "DEFAULT_TEST_TIMEOUT = 300.0\n"
    "\n"
    "def verify(component_id, repo_root, judge=None, test_author=None):\n"
    "    _log('verify', component_id=component_id)\n"
    "    return _report(component_id)\n"
    "\n"
    "def main(argv=None):\n"
    "    return 0\n"
)

LICENSE_SCANNER_SRC = (
    "def scan(component_id, repo_root):\n"
    "    _log('license_scan', component_id=component_id)\n"
    "    return _license(component_id)\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return 'license_scanner@4.0.0-no-reference-corpus'\n"
    "\n"
    "def main(argv=None):\n"
    "    return 0\n"
)

SECRET_SCANNER_SRC = (
    "def scan(repo_root):\n"
    "    _log('secret_scan')\n"
    "    return _secret()\n"
    "\n"
    "def scan_files(paths, repo_root=None):\n"
    "    _log('secret_scan_files')\n"
    "    r = _secret()\n"
    "    r['scope'] = 'precommit'\n"
    "    return r\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return 'secret_scanner@4.0.0+detect-secrets.1.5.0'\n"
    "\n"
    "class AllowlistInvalidError(Exception):\n"
    "    pass\n"
    "\n"
    "def propose(repo_root):\n"
    "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    "\n"
    "def main(argv=None):\n"
    "    return 0\n"
)

PROVENANCE_WRITER_SRC = (
    "class InvalidSealedInputError(Exception):\n"
    "    pass\n"
    "\n"
    "class MissingInputError(Exception):\n"
    "    pass\n"
    "\n"
    "def write_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_provenance', component_id=component_id)\n"
    "    return None\n"
    "\n"
    "def write_sealed_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_sealed_provenance', component_id=component_id)\n"
    "    return None\n"
    "\n"
    "def code_files(component_id, repo_root):\n"
    "    _log('code_files', component_id=component_id)\n"
    "    return {}\n"
    "\n"
    "def main(argv=None):\n"
    "    return 0\n"
)

SPEC_REVIEWER_SRC = (
    "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
    "    _log('check')\n"
    "    return {'targets': list(targets), 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
    "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
    "\n"
    "def glossary_judge(model, llm_backend=None):\n"
    "    def judge(term, local_text, glossary_text):\n"
    "        return None\n"
    "    return judge\n"
    "\n"
    "def open_contradictions(component_id, repo_root):\n"
    "    _log('open_contradictions', component_id=component_id)\n"
    "    return []\n"
    "\n"
    "def main(argv=None):\n"
    "    return 0\n"
)


FAKES = {
    ("provenance-checker", "provenance_checker"): PROVENANCE_CHECKER_SRC,
    ("spec-bundle-assembler", "spec_bundle_assembler"): SPEC_BUNDLE_ASSEMBLER_SRC,
    ("generation-loop", "generation_loop"): VERIFICATION_REPORT_SRC + GENERATION_LOOP_SRC,
    ("provenance-tracker", "provenance_tracker"): PROVENANCE_TRACKER_SRC,
    ("verifier-orchestrator", "verifier_orchestrator"): VERIFICATION_REPORT_SRC + VERIFIER_SRC,
    ("license-scanner", "license_scanner"): LICENSE_SRC + LICENSE_SCANNER_SRC,
    ("secret-scanner", "secret_scanner"): SECRET_SRC + SECRET_SCANNER_SRC,
    ("provenance-writer", "provenance_writer"): PROVENANCE_WRITER_SRC,
    ("spec-reviewer", "spec_reviewer"): SPEC_REVIEWER_SRC,
}


def build_repo(tmp_path, toml_text=None):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    log_path.write_text("", encoding="utf-8")
    for (slug, module), body in FAKES.items():
        d = repo_root / "gen" / slug
        d.mkdir(parents=True)
        (d / (module + ".py")).write_text(_prelude(log_path) + body, encoding="utf-8")
    comp_dir = repo_root / "specs" / "components" / "foo"
    comp_dir.mkdir(parents=True)
    (comp_dir / "component.md").write_text(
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
        "A fixture component.\n",
        encoding="utf-8",
    )
    if toml_text is not None:
        (repo_root / "hotdocs.toml").write_text(toml_text, encoding="utf-8")
    return repo_root, log_path


def read_calls(log_path, name):
    out = []
    for line in log_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        entry = json.loads(line)
        if entry["call"] == name:
            out.append(entry["args"])
    return out


def test_toml_values_reach_run_attempts(tmp_path, capsys):
    repo_root, log_path = build_repo(tmp_path, TOML_VALID)
    component_gate_runner.main(
        ["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root)]
    )
    capsys.readouterr()
    calls = read_calls(log_path, "run_attempts")
    assert len(calls) == 1, calls
    assert calls[0]["max_attempts"] == 5
    assert calls[0]["max_attempts_type"] == "int"
    assert calls[0]["mode"] == "agentic"


def test_flags_override_toml_values(tmp_path, capsys):
    repo_root, log_path = build_repo(tmp_path, TOML_VALID)
    component_gate_runner.main(
        [
            "generate",
            "comp-foo",
            "--model=m",
            "--repo-root=" + str(repo_root),
            "--max-attempts=1",
            "--mode=single",
        ]
    )
    capsys.readouterr()
    calls = read_calls(log_path, "run_attempts")
    assert len(calls) == 1, calls
    assert calls[0]["max_attempts"] == 1
    assert calls[0]["max_attempts_type"] == "int"
    assert calls[0]["mode"] == "single"


@pytest.mark.parametrize(
    "toml_text, extra",
    [
        (TOML_BAD_MODE, []),
        (None, ["--max-attempts=0"]),
        (None, ["--mode=turbo"]),
    ],
    ids=["toml-mode-turbo", "max-attempts-0", "mode-turbo"],
)
def test_invalid_values_are_usage_errors(tmp_path, capsys, toml_text, extra):
    repo_root, log_path = build_repo(tmp_path, toml_text)
    capsys.readouterr()
    rc = component_gate_runner.main(
        ["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root)] + extra
    )
    captured = capsys.readouterr()
    assert rc == 2
    lines = captured.err.splitlines()
    assert lines, "expected stderr output"
    assert lines[0].startswith("usage error: "), lines[0]
    assert read_calls(log_path, "run_attempts") == []