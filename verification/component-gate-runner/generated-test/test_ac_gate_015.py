# hotdocs-criterion: sha256:2b13a2e5659b3b3d2a5470aac1ec92f1fc9de3c0c7b44e919f65625d5119a317
import json
from pathlib import Path

import component_gate_runner


CONTRADICTIONS = [{"criterion_id": "AC-FOO-001", "missing": "two vs three"}]


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


LOG_HELPER = (
    "def _log(name, *args):\n"
    "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(json.dumps([name] + [str(a) for a in args]) + '\\n')\n"
    "\n"
)


def prelude(log_path):
    return "import json\nLOG = " + repr(str(log_path)) + "\n\n" + LOG_HELPER


V_FN = (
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

PROVENANCE_CHECKER = (
    "class Key:\n"
    "    def __init__(self):\n"
    "        self.spec_bundle_hash = 'sha256:h'\n"
    "        self.spec_bundle_parts = {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}\n"
    "        self.gate_versions = {'verifier': 'v@1'}\n"
    "        self.assets = []\n"
    "        self.drivers = []\n"
    "        self.indirect_code = {}\n"
    "        self.testing_hash = 'sha256:e'\n"
    "    def __getitem__(self, name):\n"
    "        return getattr(self, name)\n"
    "\n"
    "def current_sealed_key(component_id, repo_root):\n"
    "    _log('current_sealed_key', component_id, repo_root)\n"
    "    return None\n"
    "\n"
    "def current_provenance_key(component_id, repo_root):\n"
    "    _log('current_provenance_key', component_id, repo_root)\n"
    "    return Key()\n"
    "\n"
    "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
    "    _log('check_provenance', component_id, repo_root)\n"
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
    "    _log('check_sealed_provenance', component_id, repo_root)\n"
    "    return {\n"
    "        'hit': False, 'sealed': False, 'reason': 'not_sealed',\n"
    "        'verification_report': None, 'license_scan': None, 'secret_scan': None,\n"
    "        'owners': None, 'source_hash': None, 'written_at': None,\n"
    "    }\n"
)

SPEC_BUNDLE_ASSEMBLER = (
    "class PreconditionFailure(Exception):\n"
    "    pass\n"
    "\n"
    "def assemble(component_id, repo_root, mode='cold'):\n"
    "    _log('assemble', component_id, repo_root, mode)\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'spec_bundle_hash': 'sha256:h',\n"
    "        'spec': '', 'interface': '', 'constraints': '',\n"
    "        'dependency_interfaces': {}, 'dependency_context': {},\n"
    "        'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
    "        'hint_code': None,\n"
    "        'spec_bundle_parts': {'spec': 'sha256:s', 'dependency_code': 'sha256:d'},\n"
    "        'indirect_code': {}, 'testing_hash': 'sha256:e',\n"
    "    }\n"
    "\n"
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    _log('assemble_criterion', component_id, criterion_id, repo_root)\n"
    "    return {\n"
    "        'component_id': component_id, 'criterion_id': criterion_id,\n"
    "        'covers': '', 'criterion_text': '', 'requirement_text': '',\n"
    "        'interface': '', 'glossary': '', 'dependency_interfaces': {},\n"
    "        'testing': '', 'fixtures': {},\n"
    "    }\n"
    "\n"
    "def criterion_headers(component_id, repo_root):\n"
    "    _log('criterion_headers', component_id, repo_root)\n"
    "    return {}\n"
)

GENERATION_LOOP = (
    V_FN
    + "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
    "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
    "                 on_attempt=None):\n"
    "    _log('run_attempts', component_id, repo_root, model)\n"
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
    "            'component_id': component_id, 'spec_bundle_hash': 'sha256:h',\n"
    "            'model': 'm', 'prompt_version': 'v1', 'cache_hit': False,\n"
    "            'files': {'foo.py': 'x = 1\\n'}, 'model_call_error': None,\n"
    "            'refused': None, 'retry_feedback': None, 'mode': 'single',\n"
    "            'transcript_sha256': None, 'turns': 1, 'tool_calls': 0,\n"
    "            'isolation': None,\n"
    "        },\n"
    "        'verification_report': _v(component_id),\n"
    "        'surface_report': {'ok': True, 'findings': []},\n"
    "    }\n"
    "\n"
    "def make_closures(model, seed, repo_root, llm_backend=None):\n"
    "    _log('make_closures', model, seed, repo_root)\n"
    "    def test_author(bundle):\n"
    "        return {'model_call_error': None, 'file': None}\n"
    "    def judge(bundle):\n"
    "        return {'result': 'pass', 'rationale': None}\n"
    "    return (test_author, judge)\n"
    "\n"
    "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
    "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
    "                      'missing_asset', 'malformed_layout')\n"
)

PROVENANCE_TRACKER = (
    "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
    "    _log('write_attempt_record', component_id, repo_root)\n"
    "    return {\n"
    "        'attempt_id': '2026-01-01T00:00:00Z-aaaaaa', 'component_id': component_id,\n"
    "        'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
    "        'generation': {}, 'verification': None,\n"
    "    }\n"
    "\n"
    "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
    "                    rerun_on_env_drift=False, rerun=None):\n"
    "    _log('check_readiness', repo_root)\n"
    "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
    "            'secret_scan': None, 'not_ready_reasons': [], 'notes': []}\n"
    "\n"
    "def last_requirement_failures(component_id, repo_root):\n"
    "    _log('last_requirement_failures', component_id, repo_root)\n"
    "    return []\n"
    "\n"
    "def main(argv=None):\n"
    "    return 0\n"
)

VERIFIER_ORCHESTRATOR = (
    V_FN
    + "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
    "DEFAULT_TEST_TIMEOUT = 300.0\n"
    "\n"
    "def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):\n"
    "    _log('verify', component_id, repo_root)\n"
    "    return _v(component_id)\n"
    "\n"
    "def main(argv=None):\n"
    "    return 0\n"
)

LICENSE_SCANNER = (
    "def scan(component_id, repo_root):\n"
    "    _log('license_scan', component_id, repo_root)\n"
    "    return {\n"
    "        'component_id': component_id, 'gate_version': 'ls@1', 'evaluated': False,\n"
    "        'reason': 'no-reference-corpus', 'similarity_score': None,\n"
    "        'block_threshold': None, 'blocked': False, 'matches': [],\n"
    "        'notified': False, 'notification_delivery_error': None, 'cache_hit': False,\n"
    "    }\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return 'ls@1'\n"
    "\n"
    "def main(argv=None):\n"
    "    return 0\n"
)

SECRET_SCANNER = (
    "def _s():\n"
    "    return {\n"
    "        'scope': 'full', 'gate_version': 'ss@1', 'flagged': False, 'matches': [],\n"
    "        'allowed': [], 'digests': [], 'unused_allowlist_entries': [],\n"
    "        'notified': False, 'notification_delivery_error': None, 'cache_hit': False,\n"
    "    }\n"
    "\n"
    "def scan(repo_root):\n"
    "    _log('secret_scan', repo_root)\n"
    "    return _s()\n"
    "\n"
    "def scan_files(paths, repo_root=None):\n"
    "    _log('secret_scan_files', repo_root)\n"
    "    result = _s()\n"
    "    result['scope'] = 'precommit'\n"
    "    return result\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return 'ss@1'\n"
    "\n"
    "def propose(repo_root):\n"
    "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    "\n"
    "def main(argv=None):\n"
    "    return 0\n"
)

PROVENANCE_WRITER = (
    "def write_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_provenance', component_id, repo_root)\n"
    "    return None\n"
    "\n"
    "def write_sealed_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_sealed_provenance', component_id, repo_root)\n"
    "    return None\n"
    "\n"
    "def code_files(component_id, repo_root):\n"
    "    _log('code_files', component_id, repo_root)\n"
    "    return {}\n"
    "\n"
    "def main(argv=None):\n"
    "    return 0\n"
)


def spec_reviewer_source(raises):
    if raises:
        body = "    raise RuntimeError('x')\n"
    else:
        body = "    return " + repr(CONTRADICTIONS) + "\n"
    return (
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions', component_id, repo_root)\n"
        + body
        + "\n"
        "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        "    _log('check', repo_root)\n"
        "    return {'targets': list(targets), 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
        "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [],\n"
        "            'degraded': False}\n"
        "\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    def judge(term, local_text, glossary_text):\n"
        "        return None\n"
        "    return judge\n"
        "\n"
        "def main(argv=None):\n"
        "    return 0\n"
    )


def write_module(repo_root, slug, source):
    module = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(source, encoding="utf-8")


def build_repo(root, raises=False):
    repo_root = root
    repo_root.mkdir(parents=True, exist_ok=True)
    log = repo_root.parent / (repo_root.name + "-calls.log")
    if log.exists():
        log.unlink()
    pre = prelude(log)
    write_module(repo_root, "provenance-checker", pre + PROVENANCE_CHECKER)
    write_module(repo_root, "spec-bundle-assembler", pre + SPEC_BUNDLE_ASSEMBLER)
    write_module(repo_root, "generation-loop", pre + GENERATION_LOOP)
    write_module(repo_root, "provenance-tracker", pre + PROVENANCE_TRACKER)
    write_module(repo_root, "verifier-orchestrator", pre + VERIFIER_ORCHESTRATOR)
    write_module(repo_root, "license-scanner", pre + LICENSE_SCANNER)
    write_module(repo_root, "secret-scanner", pre + SECRET_SCANNER)
    write_module(repo_root, "provenance-writer", pre + PROVENANCE_WRITER)
    write_module(repo_root, "spec-reviewer", pre + spec_reviewer_source(raises))
    comp = repo_root / "specs" / "components" / "foo"
    comp.mkdir(parents=True, exist_ok=True)
    (comp / "component.md").write_text(
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "sealed: true\n"
        "source_path: legacy/foo/\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Foo\n",
        encoding="utf-8",
    )
    return repo_root, log


def read_calls(log):
    if not log.exists():
        return []
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines() if line.strip()]


def names(calls):
    return [c[0] for c in calls]


FORBIDDEN = ["assemble", "run_attempts", "verify", "license_scan", "secret_scan", "write_provenance"]


def test_contradiction_blocks_run(tmp_path):
    repo_root, log = build_repo(tmp_path / "repo-block")
    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")
    assert field(result, "blocked") is True
    assert field(result, "block_reason") == "spec_contradiction"
    assert field(result, "contradictions") == CONTRADICTIONS
    calls = read_calls(log)
    called = names(calls)
    assert "open_contradictions" in called
    oc = [c for c in calls if c[0] == "open_contradictions"][0]
    assert oc[1] == "comp-foo"
    assert oc[2] == str(repo_root)
    for name in FORBIDDEN:
        assert name not in called, name


def test_main_reports_contradiction(tmp_path, capsys):
    repo_root, log = build_repo(tmp_path / "repo-main")
    code = component_gate_runner.main(
        ["generate", "comp-foo", "--model=m", "--repo-root", str(repo_root)]
    )
    captured = capsys.readouterr()
    text = captured.out + captured.err
    assert code == 1
    assert "spec_contradiction" in text
    assert "AC-FOO-001: contradiction: two vs three" in text


def test_allow_gaps_goes_on(tmp_path):
    repo_root, log = build_repo(tmp_path / "repo-gaps")
    result = component_gate_runner.run_component_gates(
        "comp-foo", repo_root, "m", allow_gaps=True
    )
    called = names(read_calls(log))
    assert called.count("run_attempts") == 1
    assert field(result, "contradictions") == CONTRADICTIONS


def test_raising_open_contradictions_goes_on(tmp_path):
    repo_root, log = build_repo(tmp_path / "repo-raise", raises=True)
    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")
    called = names(read_calls(log))
    assert "open_contradictions" in called
    assert called.count("run_attempts") == 1
    assert field(result, "contradictions") == []