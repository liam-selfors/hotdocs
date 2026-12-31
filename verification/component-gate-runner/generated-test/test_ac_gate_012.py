# hotdocs-criterion: sha256:b27cfac958d915143f2df9a3974d817ea3e8af2ab0bc4b80988b9999a0e45780
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


TEST_REL = Path("verification") / "foo" / "generated-test" / "test_ac_foo_001.py"


def _prelude(log, test_file):
    return (
        "import json\n"
        "import os\n"
        "\n"
        "LOG = " + repr(str(log)) + "\n"
        "TEST_FILE = " + repr(str(test_file)) + "\n"
        "\n"
        "class R(dict):\n"
        "    def __getattr__(self, name):\n"
        "        try:\n"
        "            return self[name]\n"
        "        except KeyError:\n"
        "            raise AttributeError(name)\n"
        "\n"
        "def _log(name, **extra):\n"
        "    entry = {'name': name}\n"
        "    entry.update(extra)\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(json.dumps(entry) + '\\n')\n"
        "\n"
        "def _V(cid):\n"
        "    return R(component_id=cid, criteria=[], requirement_results={},\n"
        "             interface_drift=False, interface_drift_findings=[],\n"
        "             mutation_score=1.0, mutation_error=None, mutation_threshold=0.8,\n"
        "             mutation_mutants=10, mutation_killed=10, mutation_survivors=[],\n"
        "             assets=[], drivers=[], containment='contained by the caller',\n"
        "             overall='pass')\n"
        "\n"
        "def _L(cid):\n"
        "    return R(component_id=cid, gate_version='ls@1', evaluated=False,\n"
        "             reason='no-reference-corpus', similarity_score=None,\n"
        "             block_threshold=None, blocked=False, matches=[], notified=False,\n"
        "             notification_delivery_error=None, cache_hit=False)\n"
        "\n"
        "def _S():\n"
        "    return R(scope='full', gate_version='ss@1', flagged=False, matches=[],\n"
        "             allowed=[], digests=[], unused_allowlist_entries=[], notified=False,\n"
        "             notification_delivery_error=None, cache_hit=False)\n"
        "\n"
    )


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def build(root, hit, manifest):
    root.mkdir(parents=True, exist_ok=True)
    log = root / "calls.log"
    test_file = root / TEST_REL
    pre = _prelude(log, test_file)

    _write(
        root / "specs" / "components" / "foo" / "component.md",
        "---\nid: comp-foo\ntitle: Foo\nstatus: draft\nowners: [pipeline-team]\n"
        "depends_on: []\n---\n\n# Foo\n\n## Purpose\n\nA fixture component.\n",
    )
    _write(
        root / "specs" / "components" / "foo" / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n\n**R-FOO-001** - foo MUST work.\n",
    )
    _write(
        root / "specs" / "components" / "foo" / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: generated-test\n\n"
        "```gherkin\nGiven foo\nWhen it runs\nThen it works\n```\n",
    )
    _write(test_file, "def test_ac_foo_001():\n    assert True\n")

    if manifest:
        data = {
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
        _write(root / "gen" / "foo" / ".provenance.json", json.dumps(data))

    gen = root / "gen"

    _write(
        gen / "provenance-checker" / "provenance_checker.py",
        pre
        + "HIT = " + repr(bool(hit)) + "\n\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key')\n"
        "    return None\n\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key')\n"
        "    return R(spec_bundle_hash='sha256:h',\n"
        "             spec_bundle_parts={'spec': 'sha256:s', 'dependency_code': 'sha256:d'},\n"
        "             gate_versions={'verifier': 'v@1'}, assets=[], drivers=[],\n"
        "             indirect_code={}, testing_hash='sha256:e')\n\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance')\n"
        "    if HIT:\n"
        "        return R(hit=True, reason=None, verification_report=_V(component_id),\n"
        "                 license_scan=_L(component_id), secret_scan=_S(),\n"
        "                 environment_changes=[], environment_error=None,\n"
        "                 code_changes=[], notes=[])\n"
        "    return R(hit=False, reason='spec changed', verification_report=None,\n"
        "             license_scan=None, secret_scan=None, environment_changes=[],\n"
        "             environment_error=None, code_changes=[], notes=[])\n\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance')\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed',\n"
        "            'verification_report': None, 'license_scan': None, 'secret_scan': None,\n"
        "            'owners': None, 'source_hash': None, 'written_at': None}\n",
    )

    _write(
        gen / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        pre
        + "class PreconditionFailure(Exception):\n"
        "    pass\n\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble')\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:h',\n"
        "            'spec': 'spec', 'interface': 'interface', 'constraints': '',\n"
        "            'dependency_interfaces': {}, 'dependency_context': {},\n"
        "            'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
        "            'hint_code': None,\n"
        "            'spec_bundle_parts': {'spec': 'sha256:s', 'dependency_code': 'sha256:d'},\n"
        "            'indirect_code': {}, 'testing_hash': 'sha256:e'}\n\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion')\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id,\n"
        "            'covers': 'R-FOO-001', 'criterion_text': '', 'requirement_text': '',\n"
        "            'interface': '', 'glossary': '', 'dependency_interfaces': {},\n"
        "            'testing': '', 'fixtures': {}}\n\n"
        "def criterion_headers(component_id, repo_root):\n"
        "    _log('criterion_headers')\n"
        "    return {'AC-FOO-001': '# AC-FOO-001'}\n",
    )

    _write(
        gen / "generation-loop" / "generation_loop.py",
        pre
        + "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single',\n"
        "                 max_attempts=3, retry_feedback=None, seed=0, llm_backend=None,\n"
        "                 allow_unisolated_exec=False, on_attempt=None):\n"
        "    _log('run_attempts', exists=os.path.exists(TEST_FILE))\n"
        "    return R(passed=True, stop_reason='passed',\n"
        "             attempts=[{'number': 1, 'outcome': 'passed', 'retry_feedback': [],\n"
        "                        'error_category': None, 'surface_ok': True, 'overall': 'pass',\n"
        "                        'failed_requirements': [], 'transcript_sha256': None,\n"
        "                        'reauthored_tests': []}],\n"
        "             generation_result=R(component_id=component_id, spec_bundle_hash='sha256:h',\n"
        "                                 model='m', prompt_version='v1', cache_hit=False,\n"
        "                                 files={'foo.py': 'x = 1\\n'}, model_call_error=None,\n"
        "                                 refused=None, retry_feedback=None, mode='single',\n"
        "                                 transcript_sha256=None, turns=1, tool_calls=0,\n"
        "                                 isolation=None),\n"
        "             verification_report=_V(component_id),\n"
        "             surface_report={'ok': True, 'findings': []})\n\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures')\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n",
    )

    _write(
        gen / "provenance-tracker" / "provenance_tracker.py",
        pre
        + "def write_attempt_record(component_id, generation_result, verification_report,\n"
        "                         spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record')\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-a1b2c3', 'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': {}, 'verification': None}\n\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None,\n"
        "                    *, rerun_on_env_drift=False, rerun=None):\n"
        "    _log('check_readiness')\n"
        "    return {'scope': 'whole-corpus', 'ready': True, 'components': {},\n"
        "            'capabilities': {}, 'secret_scan': None, 'not_ready_reasons': [],\n"
        "            'notes': []}\n\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    _log('last_requirement_failures')\n"
        "    return []\n",
    )

    _write(
        gen / "verifier-orchestrator" / "verifier_orchestrator.py",
        pre
        + "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n\n"
        "def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):\n"
        "    _log('verify', exists=os.path.exists(TEST_FILE))\n"
        "    return _V(component_id)\n",
    )

    _write(
        gen / "license-scanner" / "license_scanner.py",
        pre
        + "def scan(component_id, repo_root):\n"
        "    _log('license_scan')\n"
        "    return _L(component_id)\n\n"
        "def gate_version(repo_root):\n"
        "    return 'ls@1'\n",
    )

    _write(
        gen / "secret-scanner" / "secret_scanner.py",
        pre
        + "class AllowlistInvalidError(Exception):\n"
        "    pass\n\n"
        "def scan(repo_root):\n"
        "    _log('secret_scan')\n"
        "    return _S()\n\n"
        "def scan_files(paths, repo_root=None):\n"
        "    _log('scan_files')\n"
        "    s = _S()\n"
        "    s['scope'] = 'precommit'\n"
        "    return s\n\n"
        "def gate_version(repo_root):\n"
        "    return 'ss@1'\n\n"
        "def propose(repo_root):\n"
        "    _log('propose')\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n",
    )

    _write(
        gen / "provenance-writer" / "provenance_writer.py",
        pre
        + "class InvalidSealedInputError(Exception):\n"
        "    pass\n\n"
        "class MissingInputError(Exception):\n"
        "    pass\n\n"
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance')\n"
        "    return None\n\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance')\n"
        "    return None\n\n"
        "def code_files(component_id, repo_root):\n"
        "    _log('code_files')\n"
        "    return {}\n",
    )

    _write(
        gen / "spec-reviewer" / "spec_reviewer.py",
        pre
        + "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions')\n"
        "    return []\n\n"
        "def check(targets, repo_root, model=None, *, llm_backend=None,\n"
        "          write_proposals=False, fresh=False):\n"
        "    _log('check')\n"
        "    return {'targets': list(targets), 'criteria_checked': [], 'findings': [],\n"
        "            'gaps': [], 'writable': {}, 'lint_findings': [], 'proposals': [],\n"
        "            'cached': [], 'degraded': False}\n\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    def judge(term, local_text, glossary_text):\n"
        "        return None\n"
        "    return judge\n\n"
        "def main(argv=None):\n"
        "    return 0\n",
    )

    return log, test_file


def read_log(log):
    if not log.exists():
        return []
    return [json.loads(line) for line in log.read_text().splitlines() if line.strip()]


def entries(log, name):
    return [e for e in read_log(log) if e["name"] == name]


def test_miss_deletes_reauthored_test_before_run_attempts(tmp_path):
    root = tmp_path / "repo"
    log, test_file = build(root, hit=False, manifest=False)
    assert test_file.exists()

    component_gate_runner.main([
        "generate", "comp-foo", "--model=m", "--reauthor=AC-FOO-001",
        "--repo-root=" + str(root),
    ])

    calls = entries(log, "run_attempts")
    assert calls, read_log(log)
    assert all(c["exists"] is False for c in calls)


def test_hit_with_reauthor_reverifies_without_test_file(tmp_path):
    root = tmp_path / "repo"
    log, test_file = build(root, hit=True, manifest=True)
    assert test_file.exists()

    rc = component_gate_runner.main([
        "generate", "comp-foo", "--model=m", "--reauthor=AC-FOO-001",
        "--repo-root=" + str(root),
    ])

    assert rc == 0
    verifies = entries(log, "verify")
    assert verifies, read_log(log)
    assert all(v["exists"] is False for v in verifies)
    assert entries(log, "run_attempts") == []
    assert len(entries(log, "write_provenance")) == 1


def test_hit_without_reauthor_short_circuits(tmp_path):
    root = tmp_path / "repo"
    log, test_file = build(root, hit=True, manifest=True)

    rc = component_gate_runner.main([
        "generate", "comp-foo", "--model=m", "--repo-root=" + str(root),
    ])

    assert rc == 0
    assert test_file.exists()
    assert entries(log, "verify") == []
    assert entries(log, "write_provenance") == []


def test_reauthor_unknown_criterion_is_usage_error(tmp_path, capsys):
    root = tmp_path / "repo"
    log, test_file = build(root, hit=True, manifest=True)
    capsys.readouterr()

    rc = component_gate_runner.main([
        "generate", "comp-foo", "--model=m", "--reauthor=AC-FOO-009",
        "--repo-root=" + str(root),
    ])

    assert rc == 2
    err = capsys.readouterr().err
    lines = err.splitlines()
    assert lines, err
    assert lines[0].startswith("usage error: ")
    assert "AC-FOO-009 is not a generated-test criterion of comp-foo" in lines[0]
    assert read_log(log) == []
    assert test_file.exists()