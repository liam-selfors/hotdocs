# hotdocs-criterion: sha256:c7289b428e063068f03ee9a4610312535dbb6759f85430035225fc2636e33871
import json
from pathlib import Path

import component_gate_runner


T = "verification/foo/generated-test/"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


PRELUDE = (
    "import json\n"
    "from pathlib import Path\n"
    "\n"
    "T = 'verification/foo/generated-test/'\n"
    "\n"
    "class _R(dict):\n"
    "    def __getattr__(self, name):\n"
    "        try:\n"
    "            return self[name]\n"
    "        except KeyError:\n"
    "            raise AttributeError(name)\n"
    "    def to_dict(self):\n"
    "        return dict(self)\n"
    "\n"
    "def _log(fn, **kw):\n"
    "    entry = {'fn': fn}\n"
    "    entry.update(kw)\n"
    "    with open(LOG, 'a') as f:\n"
    "        f.write(json.dumps(entry, default=str) + '\\n')\n"
    "\n"
    "def _tests(repo_root):\n"
    "    d = Path(repo_root) / T\n"
    "    return {n: (d / n).exists() for n in ('test_ac_foo_001.py', 'test_ac_foo_002.py')}\n"
    "\n"
    "def _v(cid):\n"
    "    return _R(component_id=cid, criteria=[], requirement_results={},\n"
    "              interface_drift=False, interface_drift_findings=[],\n"
    "              mutation_score=1.0, mutation_error=None, mutation_threshold=0.8,\n"
    "              mutation_mutants=10, mutation_killed=10, mutation_survivors=[],\n"
    "              assets=[], drivers=[], containment='contained by the caller',\n"
    "              overall='pass')\n"
    "\n"
    "def _l(cid):\n"
    "    return _R(component_id=cid, gate_version='ls@1', evaluated=False,\n"
    "              reason='no-reference-corpus', similarity_score=None,\n"
    "              block_threshold=None, blocked=False, matches=[], notified=False,\n"
    "              notification_delivery_error=None, cache_hit=False)\n"
    "\n"
    "def _s():\n"
    "    return _R(scope='full', gate_version='ss@1', flagged=False, matches=[],\n"
    "              allowed=[], digests=[], unused_allowlist_entries=[], notified=False,\n"
    "              notification_delivery_error=None, cache_hit=False)\n"
    "\n"
)


PROVENANCE_CHECKER = (
    "def current_sealed_key(component_id, repo_root):\n"
    "    _log('current_sealed_key')\n"
    "    return None\n"
    "\n"
    "def current_provenance_key(component_id, repo_root):\n"
    "    _log('current_provenance_key')\n"
    "    return _R(spec_bundle_hash='sha256:h',\n"
    "              spec_bundle_parts={'spec': 'sha256:s', 'dependency_code': 'sha256:d'},\n"
    "              gate_versions={'verifier': 'v@1'}, assets=[], drivers=[],\n"
    "              indirect_code={}, testing_hash='sha256:e')\n"
    "\n"
    "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
    "    _log('check_provenance')\n"
    "    return _R(hit=False, reason=REASON, verification_report=None,\n"
    "              license_scan=None, secret_scan=None, environment_changes=[],\n"
    "              environment_error=None, code_changes=list(CODE_CHANGES), notes=[])\n"
    "\n"
    "def check_sealed_provenance(component_id, repo_root):\n"
    "    _log('check_sealed_provenance')\n"
    "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed',\n"
    "            'verification_report': None, 'license_scan': None,\n"
    "            'secret_scan': None, 'owners': None, 'source_hash': None,\n"
    "            'written_at': None}\n"
)

SPEC_BUNDLE_ASSEMBLER = (
    "class PreconditionFailure(Exception):\n"
    "    pass\n"
    "\n"
    "def assemble(component_id, repo_root, mode='cold'):\n"
    "    _log('assemble', mode=mode)\n"
    "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:h',\n"
    "            'spec': '', 'interface': '', 'constraints': '',\n"
    "            'dependency_interfaces': {}, 'dependency_context': {},\n"
    "            'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
    "            'hint_code': None,\n"
    "            'spec_bundle_parts': {'spec': 'sha256:s', 'dependency_code': 'sha256:d'},\n"
    "            'indirect_code': {}, 'testing_hash': 'sha256:e'}\n"
    "\n"
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    _log('assemble_criterion')\n"
    "    return {'component_id': component_id, 'criterion_id': criterion_id,\n"
    "            'covers': '', 'criterion_text': '', 'requirement_text': '',\n"
    "            'interface': '', 'glossary': '', 'dependency_interfaces': {},\n"
    "            'testing': '', 'fixtures': {}}\n"
    "\n"
    "def criterion_headers(component_id, repo_root):\n"
    "    _log('criterion_headers')\n"
    "    return {}\n"
)

GENERATION_LOOP = (
    "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
    "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
    "                      'missing_asset', 'malformed_layout')\n"
    "\n"
    "def make_closures(model, seed, repo_root, llm_backend=None):\n"
    "    _log('make_closures')\n"
    "    def test_author(bundle):\n"
    "        return {'model_call_error': None, 'file': None}\n"
    "    def judge(bundle):\n"
    "        return {'result': 'pass', 'rationale': None}\n"
    "    return (test_author, judge)\n"
    "\n"
    "def run_attempts(component_id, bundle, repo_root, model, *, mode='single',\n"
    "                 max_attempts=3, retry_feedback=None, seed=0, llm_backend=None,\n"
    "                 allow_unisolated_exec=False, on_attempt=None):\n"
    "    _log('run_attempts', tests=_tests(repo_root))\n"
    "    gen = _R(component_id=component_id, spec_bundle_hash='sha256:h', model='m',\n"
    "             prompt_version='v1', cache_hit=False, files={'foo.py': 'x = 1\\n'},\n"
    "             model_call_error=None, refused=None, retry_feedback=None,\n"
    "             mode='single', transcript_sha256=None, turns=1, tool_calls=0,\n"
    "             isolation=None)\n"
    "    attempt = {'number': 1, 'outcome': 'passed', 'retry_feedback': [],\n"
    "               'error_category': None, 'surface_ok': True, 'overall': 'pass',\n"
    "               'failed_requirements': [], 'transcript_sha256': None,\n"
    "               'reauthored_tests': []}\n"
    "    return _R(passed=True, stop_reason='passed', attempts=[attempt],\n"
    "              generation_result=gen, verification_report=_v(component_id),\n"
    "              surface_report={'ok': True, 'findings': []})\n"
)

VERIFIER_ORCHESTRATOR = (
    "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
    "DEFAULT_TEST_TIMEOUT = 300.0\n"
    "\n"
    "def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):\n"
    "    _log('verify', tests=_tests(repo_root))\n"
    "    return _v(component_id)\n"
)

LICENSE_SCANNER = (
    "def scan(component_id, repo_root):\n"
    "    _log('license_scan')\n"
    "    return _l(component_id)\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return 'ls@1'\n"
)

SECRET_SCANNER = (
    "def scan(repo_root):\n"
    "    _log('secret_scan')\n"
    "    return _s()\n"
    "\n"
    "def scan_files(paths, repo_root=None):\n"
    "    _log('scan_files')\n"
    "    return _s()\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return 'ss@1'\n"
    "\n"
    "def propose(repo_root):\n"
    "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
)

PROVENANCE_WRITER = (
    "def write_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_provenance')\n"
    "    return None\n"
    "\n"
    "def write_sealed_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_sealed_provenance')\n"
    "    return None\n"
    "\n"
    "def code_files(component_id, repo_root):\n"
    "    return {}\n"
)

PROVENANCE_TRACKER = (
    "def write_attempt_record(component_id, generation_result, verification_report,\n"
    "                         spec_bundle_hash, repo_root):\n"
    "    _log('write_attempt_record')\n"
    "    return {'attempt_id': '2026-01-01T00:00:00Z-a', 'component_id': component_id,\n"
    "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
    "            'generation': {}, 'verification': None}\n"
    "\n"
    "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None,\n"
    "                    *, rerun_on_env_drift=False, rerun=None):\n"
    "    return {'scope': 'whole-corpus', 'ready': True, 'components': {},\n"
    "            'capabilities': {}, 'secret_scan': None, 'not_ready_reasons': [],\n"
    "            'notes': []}\n"
    "\n"
    "def last_requirement_failures(component_id, repo_root):\n"
    "    return []\n"
)

SPEC_REVIEWER = (
    "def open_contradictions(component_id, repo_root):\n"
    "    _log('open_contradictions')\n"
    "    return []\n"
    "\n"
    "def check(targets, repo_root, model=None, *, llm_backend=None,\n"
    "          write_proposals=False, fresh=False):\n"
    "    return {'targets': list(targets), 'criteria_checked': [], 'findings': [],\n"
    "            'gaps': [], 'writable': {}, 'lint_findings': [], 'proposals': [],\n"
    "            'cached': [], 'degraded': False}\n"
    "\n"
    "def glossary_judge(model, llm_backend=None):\n"
    "    def judge(term, local_text, glossary_text):\n"
    "        return None\n"
    "    return judge\n"
    "\n"
    "def main(argv=None):\n"
    "    return 0\n"
)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def build(tmp_path, reason, code_changes):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    log.write_text("")
    head = "LOG = " + repr(str(log)) + "\n" + PRELUDE

    checker = (
        head
        + "REASON = " + repr(reason) + "\n"
        + "CODE_CHANGES = " + repr(list(code_changes)) + "\n\n"
        + PROVENANCE_CHECKER
    )
    stand_ins = {
        "provenance-checker": checker,
        "spec-bundle-assembler": head + SPEC_BUNDLE_ASSEMBLER,
        "generation-loop": head + GENERATION_LOOP,
        "verifier-orchestrator": head + VERIFIER_ORCHESTRATOR,
        "license-scanner": head + LICENSE_SCANNER,
        "secret-scanner": head + SECRET_SCANNER,
        "provenance-writer": head + PROVENANCE_WRITER,
        "provenance-tracker": head + PROVENANCE_TRACKER,
        "spec-reviewer": head + SPEC_REVIEWER,
    }
    for slug, src in stand_ins.items():
        write(repo_root / "gen" / slug / (slug.replace("-", "_") + ".py"), src)

    manifest = {
        "model_pin": "m0",
        "prompt_version": "v9",
        "retry_feedback": None,
        "attempts": 2,
        "attempt_history": [{"number": 1, "outcome": "passed"}],
        "generation": {
            "mode": "agentic",
            "generator_version": "g@1",
            "transcript_sha256": None,
            "turns": 4,
            "tool_calls": 7,
            "isolation": "seatbelt",
        },
    }
    write(repo_root / "gen" / "foo" / ".provenance.json", json.dumps(manifest))

    acc = repo_root / "specs" / "components" / "foo" / "acceptance"
    write(acc / "AC-FOO-001.md", "# AC-FOO-001\n\nKind: generated-test\n")
    write(acc / "AC-FOO-002.md", "# AC-FOO-002\n\nKind: generated-test\n")

    write(repo_root / T / "test_ac_foo_001.py", "x = 1")
    write(repo_root / T / "test_ac_foo_002.py", "x = 1")
    return repo_root, log


def read_calls(log):
    return [json.loads(line) for line in log.read_text().splitlines() if line.strip()]


def named(calls, fn):
    return [c for c in calls if c["fn"] == fn]


def test_tests_differ_deletes_changed_test_and_reverifies(tmp_path):
    repo_root, log = build(tmp_path, "tests differ", [T + "test_ac_foo_002.py"])

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    calls = read_calls(log)
    verifies = named(calls, "verify")
    assert len(verifies) >= 1
    tests_at_verify = verifies[0]["tests"]
    assert tests_at_verify["test_ac_foo_002.py"] is False
    assert tests_at_verify["test_ac_foo_001.py"] is True
    assert list(field(result, "removed_tests")) == [T + "test_ac_foo_002.py"]
    assert field(result, "reverified") is True
    assert named(calls, "run_attempts") == []


def test_records_differ_with_no_code_changes_reverifies_and_removes_nothing(tmp_path):
    repo_root, log = build(tmp_path, "records differ", [])

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    calls = read_calls(log)
    assert field(result, "reverified") is True
    assert list(field(result, "removed_tests")) == []
    assert named(calls, "run_attempts") == []


def test_gen_code_change_is_not_reverified_and_regenerates(tmp_path):
    repo_root, log = build(
        tmp_path,
        "spec_bundle_hash differs",
        ["gen/foo/foo.py", T + "test_ac_foo_001.py"],
    )

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    calls = read_calls(log)
    assert named(calls, "verify") == []
    runs = named(calls, "run_attempts")
    assert len(runs) == 1
    assert runs[0]["tests"]["test_ac_foo_001.py"] is False
    assert list(field(result, "removed_tests")) == [T + "test_ac_foo_001.py"]
    assert field(result, "reverified") is False