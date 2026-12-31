# hotdocs-criterion: sha256:0ac09b5d785f95c512e4c2eaa13e49a7feebc771a931fe2106930e86399542ee
import json
from pathlib import Path

import component_gate_runner


CONTRADICTIONS = [{"criterion_id": "AC-FOO-001", "missing": "two vs three"}]


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _prefix(log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "def _log(name, *args, **kwargs):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(json.dumps({'name': name, 'args': [str(a) for a in args], "
        "'kwargs': {k: str(v) for k, v in kwargs.items()}}) + '\\n')\n"
        "\n"
    )


V_SRC = (
    "def _v(cid):\n"
    "    return {'component_id': cid, 'criteria': [], 'requirement_results': {},\n"
    "            'interface_drift': False, 'interface_drift_findings': [],\n"
    "            'mutation_score': 1.0, 'mutation_error': None, 'mutation_threshold': 0.8,\n"
    "            'mutation_mutants': 10, 'mutation_killed': 10, 'mutation_survivors': [],\n"
    "            'assets': [], 'drivers': [], 'containment': 'contained by the caller',\n"
    "            'overall': 'pass'}\n"
    "\n"
)

PROVENANCE_CHECKER_SRC = (
    "class _Obj:\n"
    "    def __init__(self, **kw):\n"
    "        for k, v in kw.items():\n"
    "            setattr(self, k, v)\n"
    "        self._keys = list(kw)\n"
    "    def __getitem__(self, k):\n"
    "        return getattr(self, k)\n"
    "    def get(self, k, default=None):\n"
    "        return getattr(self, k, default)\n"
    "    def keys(self):\n"
    "        return list(self._keys)\n"
    "\n"
    "def current_sealed_key(component_id, repo_root):\n"
    "    _log('current_sealed_key', component_id, repo_root)\n"
    "    return None\n"
    "\n"
    "def current_provenance_key(component_id, repo_root):\n"
    "    _log('current_provenance_key', component_id, repo_root)\n"
    "    return _Obj(spec_bundle_hash='sha256:h',\n"
    "                spec_bundle_parts={'spec': 'sha256:s', 'dependency_code': 'sha256:d'},\n"
    "                gate_versions={'verifier': 'v@1'}, assets=[], drivers=[],\n"
    "                indirect_code={}, testing_hash='sha256:e')\n"
    "\n"
    "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
    "    _log('check_provenance', component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts)\n"
    "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
    "            'license_scan': None, 'secret_scan': None, 'environment_changes': [],\n"
    "            'environment_error': None, 'code_changes': [], 'notes': []}\n"
    "\n"
    "def check_sealed_provenance(component_id, repo_root):\n"
    "    _log('check_sealed_provenance', component_id, repo_root)\n"
    "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed',\n"
    "            'verification_report': None, 'license_scan': None, 'secret_scan': None,\n"
    "            'owners': None, 'source_hash': None, 'written_at': None}\n"
)

ASSEMBLER_SRC = (
    "class PreconditionFailure(Exception):\n"
    "    pass\n"
    "\n"
    "def assemble(component_id, repo_root, mode='cold'):\n"
    "    _log('assemble', component_id, repo_root=repo_root, mode=mode)\n"
    "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:h', 'spec': '',\n"
    "            'interface': '', 'constraints': '', 'dependency_interfaces': {},\n"
    "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
    "            'hint_code': None,\n"
    "            'spec_bundle_parts': {'spec': 'sha256:s', 'dependency_code': 'sha256:d'},\n"
    "            'indirect_code': {}, 'testing_hash': 'sha256:e'}\n"
    "\n"
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    _log('assemble_criterion', component_id, criterion_id, repo_root)\n"
    "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',\n"
    "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
    "            'dependency_interfaces': {}, 'testing': '', 'fixtures': {}}\n"
    "\n"
    "def criterion_headers(component_id, repo_root):\n"
    "    _log('criterion_headers', component_id, repo_root)\n"
    "    return {}\n"
)

LOOP_SRC = (
    V_SRC
    + "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
    "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
    "                      'missing_asset', 'malformed_layout')\n"
    "\n"
    "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
    "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
    "                 on_attempt=None):\n"
    "    _log('run_attempts', component_id, repo_root, model, mode=mode, max_attempts=max_attempts)\n"
    "    return {'passed': True, 'stop_reason': 'passed',\n"
    "            'attempts': [{'number': 1, 'outcome': 'passed', 'retry_feedback': [],\n"
    "                          'error_category': None, 'surface_ok': True, 'overall': 'pass',\n"
    "                          'failed_requirements': [], 'transcript_sha256': None,\n"
    "                          'reauthored_tests': []}],\n"
    "            'generation_result': {'component_id': component_id, 'spec_bundle_hash': 'sha256:h',\n"
    "                                  'model': 'm', 'prompt_version': 'v1', 'cache_hit': False,\n"
    "                                  'files': {'foo.py': 'x = 1\\n'}, 'model_call_error': None,\n"
    "                                  'refused': None, 'retry_feedback': None, 'mode': 'single',\n"
    "                                  'transcript_sha256': None, 'turns': 1, 'tool_calls': 0,\n"
    "                                  'isolation': None},\n"
    "            'verification_report': _v(component_id),\n"
    "            'surface_report': {'ok': True, 'findings': []}}\n"
    "\n"
    "def make_closures(model, seed, repo_root, llm_backend=None):\n"
    "    _log('make_closures', model, seed, repo_root)\n"
    "    def test_author(bundle):\n"
    "        return {'model_call_error': None, 'file': None}\n"
    "    def judge(bundle):\n"
    "        return {'result': 'pass', 'rationale': None}\n"
    "    return (test_author, judge)\n"
)

TRACKER_SRC = (
    "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
    "    _log('write_attempt_record', component_id, spec_bundle_hash, repo_root)\n"
    "    return {'attempt_id': '2026-01-01T00:00:00Z-a', 'component_id': component_id,\n"
    "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
    "            'generation': {}, 'verification': None}\n"
)

VERIFIER_SRC = (
    V_SRC
    + "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
    "DEFAULT_TEST_TIMEOUT = 300.0\n"
    "\n"
    "def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):\n"
    "    _log('verify', component_id, repo_root, mutate=mutate)\n"
    "    return _v(component_id)\n"
)

LICENSE_SRC = (
    "def scan(component_id, repo_root):\n"
    "    _log('license_scan', component_id, repo_root)\n"
    "    return {'component_id': component_id, 'gate_version': 'ls@1', 'evaluated': False,\n"
    "            'reason': 'no-reference-corpus', 'similarity_score': None,\n"
    "            'block_threshold': None, 'blocked': False, 'matches': [], 'notified': False,\n"
    "            'notification_delivery_error': None, 'cache_hit': False}\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return 'ls@1'\n"
)

SECRET_SRC = (
    "def _s():\n"
    "    return {'scope': 'full', 'gate_version': 'ss@1', 'flagged': False, 'matches': [],\n"
    "            'allowed': [], 'digests': [], 'unused_allowlist_entries': [], 'notified': False,\n"
    "            'notification_delivery_error': None, 'cache_hit': False}\n"
    "\n"
    "def scan(repo_root):\n"
    "    _log('secret_scan', repo_root)\n"
    "    return _s()\n"
    "\n"
    "def scan_files(paths, repo_root=None):\n"
    "    _log('secret_scan_files')\n"
    "    return _s()\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return 'ss@1'\n"
    "\n"
    "def propose(repo_root):\n"
    "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
)

WRITER_SRC = (
    "def write_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_provenance', component_id, repo_root)\n"
    "    return None\n"
    "\n"
    "def write_sealed_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_sealed_provenance', component_id, repo_root)\n"
    "    return None\n"
    "\n"
    "def code_files(component_id, repo_root):\n"
    "    return {}\n"
)


def _reviewer_src(raise_error):
    return (
        "RAISE = " + repr(raise_error) + "\n"
        "\n"
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions', component_id, repo_root)\n"
        "    if RAISE:\n"
        "        raise RuntimeError('x')\n"
        "    return [{'criterion_id': 'AC-FOO-001', 'missing': 'two vs three'}]\n"
        "\n"
        "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        "    _log('check')\n"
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


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def make_repo(root, raise_error=False):
    root.mkdir(parents=True, exist_ok=True)
    log = root.parent / (root.name + "-calls.log")
    if log.exists():
        log.unlink()
    pre = _prefix(log)
    gen = root / "gen"
    _write(gen / "provenance-checker" / "provenance_checker.py", pre + PROVENANCE_CHECKER_SRC)
    _write(gen / "spec-bundle-assembler" / "spec_bundle_assembler.py", pre + ASSEMBLER_SRC)
    _write(gen / "generation-loop" / "generation_loop.py", pre + LOOP_SRC)
    _write(gen / "provenance-tracker" / "provenance_tracker.py", pre + TRACKER_SRC)
    _write(gen / "verifier-orchestrator" / "verifier_orchestrator.py", pre + VERIFIER_SRC)
    _write(gen / "license-scanner" / "license_scanner.py", pre + LICENSE_SRC)
    _write(gen / "secret-scanner" / "secret_scanner.py", pre + SECRET_SRC)
    _write(gen / "provenance-writer" / "provenance_writer.py", pre + WRITER_SRC)
    _write(gen / "spec-reviewer" / "spec_reviewer.py", pre + _reviewer_src(raise_error))
    _write(
        root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Foo\n",
    )
    return log


def calls(log):
    if not log.exists():
        return []
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines() if line.strip()]


def names(log):
    return [c["name"] for c in calls(log)]


FORBIDDEN = ["assemble", "run_attempts", "verify", "license_scan", "secret_scan", "write_provenance"]


def test_contradiction_blocks_without_allow_gaps(tmp_path):
    repo_root = tmp_path / "r1"
    log = make_repo(repo_root)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    assert field(result, "blocked") is True
    assert field(result, "block_reason") == "spec_contradiction"
    assert field(result, "contradictions") == CONTRADICTIONS

    called = names(log)
    oc = [c for c in calls(log) if c["name"] == "open_contradictions"]
    assert len(oc) == 1
    assert oc[0]["args"] == ["comp-foo", str(repo_root)]
    for name in FORBIDDEN:
        assert name not in called, (name, called)


def test_main_prints_contradiction_and_returns_1(tmp_path, capsys):
    repo_root = tmp_path / "r2"
    log = make_repo(repo_root)

    code = component_gate_runner.main(
        ["generate", "comp-foo", "--model=m", "--repo-root", str(repo_root)]
    )
    out = capsys.readouterr()
    text = out.out + out.err

    assert code == 1
    assert "spec_contradiction" in text
    assert "AC-FOO-001: contradiction: two vs three" in text
    called = names(log)
    for name in FORBIDDEN:
        assert name not in called, (name, called)


def test_allow_gaps_goes_on(tmp_path):
    repo_root = tmp_path / "r3"
    log = make_repo(repo_root)

    result = component_gate_runner.run_component_gates(
        "comp-foo", repo_root, "m", allow_gaps=True
    )

    assert names(log).count("run_attempts") == 1
    assert field(result, "contradictions") == CONTRADICTIONS


def test_raising_open_contradictions_goes_on(tmp_path):
    repo_root = tmp_path / "r4"
    log = make_repo(repo_root, raise_error=True)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    assert "open_contradictions" in names(log)
    assert names(log).count("run_attempts") == 1
    assert field(result, "contradictions") == []