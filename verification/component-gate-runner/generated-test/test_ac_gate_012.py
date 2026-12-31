# hotdocs-criterion: sha256:76ce925e1db697242e1d41be4526087402df9364d0a27dd7a7a84673d7599db2
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


TEST_REL = "verification/foo/generated-test/test_ac_foo_001.py"


def make_v():
    return {
        "component_id": "comp-foo",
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


def make_l():
    return {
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


def make_s():
    return {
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


def make_key():
    return {
        "spec_bundle_hash": "sha256:h",
        "spec_bundle_parts": {"spec": "sha256:s", "dependency_code": "sha256:d"},
        "gate_versions": {"verifier": "v@1"},
        "assets": [],
        "drivers": [],
        "indirect_code": {},
        "testing_hash": "sha256:e",
    }


def make_miss(reason):
    return {
        "hit": False,
        "reason": reason,
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
        "notes": [],
    }


def make_hit():
    return {
        "hit": True,
        "reason": None,
        "verification_report": make_v(),
        "license_scan": make_l(),
        "secret_scan": make_s(),
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
        "notes": [],
    }


def make_loop():
    return {
        "passed": True,
        "stop_reason": "passed",
        "attempts": [
            {
                "number": 1,
                "outcome": "passed",
                "retry_feedback": [],
                "error_category": None,
                "surface_ok": True,
                "overall": "pass",
                "failed_requirements": [],
                "transcript_sha256": None,
                "reauthored_tests": [],
            }
        ],
        "generation_result": {
            "component_id": "comp-foo",
            "spec_bundle_hash": "sha256:h",
            "model": "m",
            "prompt_version": "v1",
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
        },
        "verification_report": make_v(),
        "surface_report": {"ok": True, "findings": []},
    }


def make_bundle():
    return {
        "component_id": "comp-foo",
        "spec_bundle_hash": "sha256:h",
        "spec": "",
        "interface": "",
        "constraints": "",
        "dependency_interfaces": {},
        "dependency_context": {},
        "dependency_usage": {},
        "vars": {},
        "glossary": "",
        "hint_code": None,
        "spec_bundle_parts": {"spec": "sha256:s", "dependency_code": "sha256:d"},
        "indirect_code": {},
        "testing_hash": "sha256:e",
    }


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def build_repo(root, check_result, with_manifest):
    log = root.parent / (root.name + "-calls.log")
    test_file = root / TEST_REL

    prelude = (
        "import copy\n"
        "import json\n"
        "import os\n"
        "import types\n"
        "LOG = " + repr(str(log)) + "\n"
        "TEST_FILE = " + repr(str(test_file)) + "\n"
        "def _rec(name, **extra):\n"
        "    entry = {'name': name}\n"
        "    entry.update(extra)\n"
        "    with open(LOG, 'a') as fh:\n"
        "        fh.write(json.dumps(entry) + '\\n')\n"
    )

    checker = (
        prelude
        + "KEY = " + repr(make_key()) + "\n"
        + "CHECK = " + repr(check_result) + "\n"
        + "def current_sealed_key(component_id, repo_root):\n"
        "    _rec('current_sealed_key')\n"
        "    return None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _rec('current_provenance_key')\n"
        "    return types.SimpleNamespace(**copy.deepcopy(KEY))\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _rec('check_provenance')\n"
        "    return copy.deepcopy(CHECK)\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _rec('check_sealed_provenance')\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None,\n"
        "            'written_at': None}\n"
    )
    write(root / "gen/provenance-checker/provenance_checker.py", checker)

    assembler = (
        prelude
        + "BUNDLE = " + repr(make_bundle()) + "\n"
        + "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _rec('assemble')\n"
        "    return copy.deepcopy(BUNDLE)\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _rec('assemble_criterion')\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': 'R-FOO-001',\n"
        "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
        "            'dependency_interfaces': {}, 'testing': '', 'fixtures': {}}\n"
        "def criterion_headers(component_id, repo_root):\n"
        "    _rec('criterion_headers')\n"
        "    return {}\n"
    )
    write(root / "gen/spec-bundle-assembler/spec_bundle_assembler.py", assembler)

    loop = (
        prelude
        + "LOOP = " + repr(make_loop()) + "\n"
        + "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
        "    _rec('run_attempts', exists=os.path.exists(TEST_FILE))\n"
        "    return copy.deepcopy(LOOP)\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _rec('make_closures')\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n"
    )
    write(root / "gen/generation-loop/generation_loop.py", loop)

    verifier = (
        prelude
        + "V = " + repr(make_v()) + "\n"
        + "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):\n"
        "    _rec('verify', exists=os.path.exists(TEST_FILE))\n"
        "    return copy.deepcopy(V)\n"
    )
    write(root / "gen/verifier-orchestrator/verifier_orchestrator.py", verifier)

    license_scanner = (
        prelude
        + "L = " + repr(make_l()) + "\n"
        + "def scan(component_id, repo_root):\n"
        "    _rec('license_scan')\n"
        "    return copy.deepcopy(L)\n"
        "def gate_version(repo_root):\n"
        "    return 'ls@1'\n"
    )
    write(root / "gen/license-scanner/license_scanner.py", license_scanner)

    secret_scanner = (
        prelude
        + "S = " + repr(make_s()) + "\n"
        + "def scan(repo_root):\n"
        "    _rec('secret_scan')\n"
        "    return copy.deepcopy(S)\n"
        "def scan_files(paths, repo_root=None):\n"
        "    _rec('secret_scan_files')\n"
        "    result = copy.deepcopy(S)\n"
        "    result['scope'] = 'precommit'\n"
        "    return result\n"
        "def gate_version(repo_root):\n"
        "    return 'ss@1'\n"
        "def propose(repo_root):\n"
        "    _rec('propose')\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    )
    write(root / "gen/secret-scanner/secret_scanner.py", secret_scanner)

    writer = (
        prelude
        + "def write_provenance(component_id, inputs, repo_root):\n"
        "    _rec('write_provenance')\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _rec('write_sealed_provenance')\n"
        "    return None\n"
        "def code_files(component_id, repo_root):\n"
        "    _rec('code_files')\n"
        "    return {}\n"
    )
    write(root / "gen/provenance-writer/provenance_writer.py", writer)

    tracker = (
        prelude
        + "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _rec('write_attempt_record')\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-a1b2c3', 'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': {}, 'verification': None}\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
        "                    rerun_on_env_drift=False, rerun=None):\n"
        "    _rec('check_readiness')\n"
        "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
        "            'secret_scan': None, 'not_ready_reasons': [], 'notes': []}\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    _rec('last_requirement_failures')\n"
        "    return []\n"
    )
    write(root / "gen/provenance-tracker/provenance_tracker.py", tracker)

    reviewer = (
        prelude
        + "def open_contradictions(component_id, repo_root):\n"
        "    _rec('open_contradictions')\n"
        "    return []\n"
        "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        "    _rec('check')\n"
        "    return {'targets': list(targets), 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
        "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    def judge(term, local_text, glossary_text):\n"
        "        return None\n"
        "    return judge\n"
        "def main(argv=None):\n"
        "    return 0\n"
    )
    write(root / "gen/spec-reviewer/spec_reviewer.py", reviewer)

    write(
        root / "specs/components/foo/component.md",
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
    write(
        root / "specs/components/foo/acceptance/AC-FOO-001.md",
        "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: generated-test\n",
    )
    write(test_file, "def test_x():\n    assert True\n")

    if with_manifest:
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
        write(root / "gen/foo/.provenance.json", json.dumps(manifest))

    return log, test_file


def read_log(log):
    if not log.exists():
        return []
    return [json.loads(line) for line in log.read_text().splitlines() if line.strip()]


def test_reauthor_on_miss_deletes_test_before_run_attempts(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    log, test_file = build_repo(root, make_miss("spec changed"), with_manifest=False)

    component_gate_runner.main(
        ["generate", "comp-foo", "--model=m", "--reauthor=AC-FOO-001", "--repo-root=" + str(root)]
    )

    calls = read_log(log)
    runs = [c for c in calls if c["name"] == "run_attempts"]
    assert len(runs) >= 1, calls
    assert runs[0]["exists"] is False


def test_reauthor_on_hit_reverifies_with_test_deleted(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    log, test_file = build_repo(root, make_hit(), with_manifest=True)

    code = component_gate_runner.main(
        ["generate", "comp-foo", "--model=m", "--reauthor=AC-FOO-001", "--repo-root=" + str(root)]
    )

    calls = read_log(log)
    assert code == 0, calls
    verifies = [c for c in calls if c["name"] == "verify"]
    assert len(verifies) >= 1, calls
    assert verifies[0]["exists"] is False
    assert [c for c in calls if c["name"] == "run_attempts"] == []
    assert len([c for c in calls if c["name"] == "write_provenance"]) == 1


def test_hit_without_reauthor_short_circuits(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    log, test_file = build_repo(root, make_hit(), with_manifest=True)

    code = component_gate_runner.main(
        ["generate", "comp-foo", "--model=m", "--repo-root=" + str(root)]
    )

    calls = read_log(log)
    assert code == 0, calls
    assert test_file.exists()
    assert [c for c in calls if c["name"] == "verify"] == []
    assert [c for c in calls if c["name"] == "write_provenance"] == []


def test_reauthor_unknown_criterion_is_usage_error(tmp_path, capsys):
    root = tmp_path / "repo"
    root.mkdir()
    log, test_file = build_repo(root, make_hit(), with_manifest=True)
    capsys.readouterr()

    code = component_gate_runner.main(
        ["generate", "comp-foo", "--model=m", "--reauthor=AC-FOO-009", "--repo-root=" + str(root)]
    )

    captured = capsys.readouterr()
    assert code == 2
    lines = captured.err.splitlines()
    assert lines, captured.err
    first = lines[0]
    assert first.startswith("usage error: ")
    assert "AC-FOO-009 is not a generated-test criterion of comp-foo" in first
    assert read_log(log) == []