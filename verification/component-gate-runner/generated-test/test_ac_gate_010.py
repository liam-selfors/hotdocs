# hotdocs-criterion: sha256:5e1b54317a9c9949a4553d76314feeef17d710f06cac57fd77ca07f57e47942b
import json
from pathlib import Path

import pytest

import component_gate_runner


VALID_TOML = "[generate]\nmax_attempts = 5\nmode = \"agentic\"\n"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


LOG_HELPER = (
    "import json\n"
    "\n"
    "def _log(entry):\n"
    "    with open(LOG, 'a', encoding='utf-8') as f:\n"
    "        f.write(json.dumps(entry) + '\\n')\n"
    "\n"
)

V_SRC = (
    "def _v(component_id):\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'criteria': [],\n"
    "        'requirement_results': {},\n"
    "        'interface_drift': False,\n"
    "        'interface_drift_findings': [],\n"
    "        'mutation_score': 1.0,\n"
    "        'mutation_error': None,\n"
    "        'mutation_threshold': 0.8,\n"
    "        'mutation_mutants': 10,\n"
    "        'mutation_killed': 10,\n"
    "        'mutation_survivors': [],\n"
    "        'assets': [],\n"
    "        'drivers': [],\n"
    "        'containment': 'contained by the caller',\n"
    "        'overall': 'pass',\n"
    "    }\n"
    "\n"
)

L_SRC = (
    "def _l(component_id):\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'gate_version': 'ls@1',\n"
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

S_SRC = (
    "def _s():\n"
    "    return {\n"
    "        'scope': 'full',\n"
    "        'gate_version': 'ss@1',\n"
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

PROVENANCE_CHECKER = (
    V_SRC + L_SRC + S_SRC +
    "def current_sealed_key(component_id, repo_root):\n"
    "    _log({'fn': 'current_sealed_key'})\n"
    "    return None\n"
    "\n"
    "def current_provenance_key(component_id, repo_root):\n"
    "    _log({'fn': 'current_provenance_key'})\n"
    "    return {\n"
    "        'spec_bundle_hash': 'sha256:h',\n"
    "        'spec_bundle_parts': {'spec': 'sha256:s', 'dependency_code': 'sha256:d'},\n"
    "        'gate_versions': {'verifier': 'v@1'},\n"
    "        'assets': [],\n"
    "        'drivers': [],\n"
    "        'indirect_code': {},\n"
    "        'testing_hash': 'sha256:e',\n"
    "    }\n"
    "\n"
    "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
    "    _log({'fn': 'check_provenance'})\n"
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
    "    _log({'fn': 'check_sealed_provenance'})\n"
    "    return {\n"
    "        'hit': False,\n"
    "        'sealed': False,\n"
    "        'reason': 'not_sealed',\n"
    "        'verification_report': None,\n"
    "        'license_scan': None,\n"
    "        'secret_scan': None,\n"
    "        'owners': None,\n"
    "        'source_hash': None,\n"
    "        'written_at': None,\n"
    "    }\n"
)

SPEC_BUNDLE_ASSEMBLER = (
    "class PreconditionFailure(Exception):\n"
    "    pass\n"
    "\n"
    "def assemble(component_id, repo_root, mode='cold'):\n"
    "    _log({'fn': 'assemble'})\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'spec_bundle_hash': 'sha256:h',\n"
    "        'spec': '',\n"
    "        'interface': '',\n"
    "        'constraints': '',\n"
    "        'dependency_interfaces': {},\n"
    "        'dependency_context': {},\n"
    "        'dependency_usage': {},\n"
    "        'vars': {},\n"
    "        'glossary': '',\n"
    "        'hint_code': None,\n"
    "        'spec_bundle_parts': {'spec': 'sha256:s', 'dependency_code': 'sha256:d'},\n"
    "        'indirect_code': {},\n"
    "        'testing_hash': 'sha256:e',\n"
    "    }\n"
    "\n"
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    _log({'fn': 'assemble_criterion'})\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'criterion_id': criterion_id,\n"
    "        'covers': '',\n"
    "        'criterion_text': '',\n"
    "        'requirement_text': '',\n"
    "        'interface': '',\n"
    "        'glossary': '',\n"
    "        'dependency_interfaces': {},\n"
    "        'testing': '',\n"
    "        'fixtures': {},\n"
    "    }\n"
    "\n"
    "def criterion_headers(component_id, repo_root):\n"
    "    _log({'fn': 'criterion_headers'})\n"
    "    return {}\n"
)

GENERATION_LOOP = (
    V_SRC +
    "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
    "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
    "                      'missing_asset', 'malformed_layout')\n"
    "\n"
    "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
    "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
    "                 on_attempt=None):\n"
    "    _log({'fn': 'run_attempts', 'mode': mode, 'max_attempts': max_attempts,\n"
    "          'is_bool': isinstance(max_attempts, bool)})\n"
    "    return {\n"
    "        'passed': True,\n"
    "        'stop_reason': 'passed',\n"
    "        'attempts': [{\n"
    "            'number': 1, 'outcome': 'passed', 'retry_feedback': [],\n"
    "            'error_category': None, 'surface_ok': True, 'overall': 'pass',\n"
    "            'failed_requirements': [], 'transcript_sha256': None,\n"
    "            'reauthored_tests': [],\n"
    "        }],\n"
    "        'generation_result': {\n"
    "            'component_id': component_id,\n"
    "            'spec_bundle_hash': 'sha256:h',\n"
    "            'model': 'm',\n"
    "            'prompt_version': 'v1',\n"
    "            'cache_hit': False,\n"
    "            'files': {'foo.py': 'x = 1\\n'},\n"
    "            'model_call_error': None,\n"
    "            'refused': None,\n"
    "            'retry_feedback': None,\n"
    "            'mode': 'single',\n"
    "            'transcript_sha256': None,\n"
    "            'turns': 1,\n"
    "            'tool_calls': 0,\n"
    "            'isolation': None,\n"
    "        },\n"
    "        'verification_report': _v(component_id),\n"
    "        'surface_report': {'ok': True, 'findings': []},\n"
    "    }\n"
    "\n"
    "def make_closures(model, seed, repo_root, llm_backend=None):\n"
    "    _log({'fn': 'make_closures'})\n"
    "    def test_author(bundle):\n"
    "        return {'model_call_error': None, 'file': None}\n"
    "    def judge(bundle):\n"
    "        return {'result': 'pass', 'rationale': None}\n"
    "    return (test_author, judge)\n"
)

PROVENANCE_TRACKER = (
    "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
    "    _log({'fn': 'write_attempt_record'})\n"
    "    return {\n"
    "        'attempt_id': '2026-01-01T00:00:00Z-a1b2c3',\n"
    "        'component_id': component_id,\n"
    "        'timestamp': '2026-01-01T00:00:00Z',\n"
    "        'spec_bundle_hash': spec_bundle_hash,\n"
    "        'generation': {},\n"
    "        'verification': None,\n"
    "    }\n"
    "\n"
    "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
    "                    rerun_on_env_drift=False, rerun=None):\n"
    "    _log({'fn': 'check_readiness'})\n"
    "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
    "            'secret_scan': None, 'not_ready_reasons': [], 'notes': []}\n"
    "\n"
    "def last_requirement_failures(component_id, repo_root):\n"
    "    _log({'fn': 'last_requirement_failures'})\n"
    "    return []\n"
)

VERIFIER_ORCHESTRATOR = (
    V_SRC +
    "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
    "DEFAULT_TEST_TIMEOUT = 300.0\n"
    "\n"
    "def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):\n"
    "    _log({'fn': 'verify'})\n"
    "    return _v(component_id)\n"
)

LICENSE_SCANNER = (
    L_SRC +
    "def scan(component_id, repo_root):\n"
    "    _log({'fn': 'license_scan'})\n"
    "    return _l(component_id)\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return 'ls@1'\n"
)

SECRET_SCANNER = (
    S_SRC +
    "def scan(repo_root):\n"
    "    _log({'fn': 'secret_scan'})\n"
    "    return _s()\n"
    "\n"
    "def scan_files(paths, repo_root=None):\n"
    "    _log({'fn': 'scan_files'})\n"
    "    r = _s()\n"
    "    r['scope'] = 'precommit'\n"
    "    return r\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return 'ss@1'\n"
    "\n"
    "def propose(repo_root):\n"
    "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
)

PROVENANCE_WRITER = (
    "def write_provenance(component_id, inputs, repo_root):\n"
    "    _log({'fn': 'write_provenance'})\n"
    "    return None\n"
    "\n"
    "def write_sealed_provenance(component_id, inputs, repo_root):\n"
    "    _log({'fn': 'write_sealed_provenance'})\n"
    "    return None\n"
    "\n"
    "def code_files(component_id, repo_root):\n"
    "    return {}\n"
)

SPEC_REVIEWER = (
    "def open_contradictions(component_id, repo_root):\n"
    "    _log({'fn': 'open_contradictions'})\n"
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

FAKES = {
    ("provenance-checker", "provenance_checker"): PROVENANCE_CHECKER,
    ("spec-bundle-assembler", "spec_bundle_assembler"): SPEC_BUNDLE_ASSEMBLER,
    ("generation-loop", "generation_loop"): GENERATION_LOOP,
    ("provenance-tracker", "provenance_tracker"): PROVENANCE_TRACKER,
    ("verifier-orchestrator", "verifier_orchestrator"): VERIFIER_ORCHESTRATOR,
    ("license-scanner", "license_scanner"): LICENSE_SCANNER,
    ("secret-scanner", "secret_scanner"): SECRET_SCANNER,
    ("provenance-writer", "provenance_writer"): PROVENANCE_WRITER,
    ("spec-reviewer", "spec_reviewer"): SPEC_REVIEWER,
}


def build_repo(tmp_path, toml_text):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    log.write_text("", encoding="utf-8")
    for (slug, module), body in FAKES.items():
        d = repo_root / "gen" / slug
        d.mkdir(parents=True)
        src = "LOG = " + repr(str(log)) + "\n" + LOG_HELPER + body
        (d / (module + ".py")).write_text(src, encoding="utf-8")
    comp = repo_root / "specs" / "components" / "foo"
    comp.mkdir(parents=True)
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
        "A fixture component.\n",
        encoding="utf-8",
    )
    if toml_text is not None:
        (repo_root / "hotdocs.toml").write_text(toml_text, encoding="utf-8")
    return repo_root, log


def read_log(log):
    entries = []
    for line in log.read_text(encoding="utf-8").splitlines():
        if line.strip():
            entries.append(json.loads(line))
    return entries


def run_attempts_calls(log):
    return [e for e in read_log(log) if e.get("fn") == "run_attempts"]


def test_file_values_reach_run_attempts(tmp_path, capsys):
    repo_root, log = build_repo(tmp_path, VALID_TOML)
    component_gate_runner.main(
        ["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root)]
    )
    calls = run_attempts_calls(log)
    assert len(calls) == 1, read_log(log)
    assert calls[0]["max_attempts"] == 5
    assert calls[0]["is_bool"] is False
    assert calls[0]["mode"] == "agentic"


def test_flags_override_file_values(tmp_path, capsys):
    repo_root, log = build_repo(tmp_path, VALID_TOML)
    component_gate_runner.main(
        [
            "generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root),
            "--max-attempts=1", "--mode=single",
        ]
    )
    calls = run_attempts_calls(log)
    assert len(calls) == 1, read_log(log)
    assert calls[0]["max_attempts"] == 1
    assert calls[0]["is_bool"] is False
    assert calls[0]["mode"] == "single"


@pytest.mark.parametrize(
    "toml_text, extra",
    [
        ("[generate]\nmode = \"turbo\"\n", []),
        (VALID_TOML, ["--max-attempts=0"]),
        (VALID_TOML, ["--mode=turbo"]),
    ],
    ids=["file-mode-turbo", "flag-max-attempts-0", "flag-mode-turbo"],
)
def test_invalid_values_are_usage_errors(tmp_path, capsys, toml_text, extra):
    repo_root, log = build_repo(tmp_path, toml_text)
    capsys.readouterr()
    rc = component_gate_runner.main(
        ["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root)] + extra
    )
    captured = capsys.readouterr()
    assert rc == 2
    lines = captured.err.splitlines()
    assert lines, "nothing written to stderr"
    assert lines[0].startswith("usage error: "), captured.err
    assert run_attempts_calls(log) == []