# hotdocs-criterion: sha256:6eb837f5e1246d02e77acb9162d11a2709663e485593e222d57d3b113bf2c0b4
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def make_v(overall):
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
        "overall": overall,
    }


L = {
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

S = {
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

KEY = {
    "spec_bundle_hash": "sha256:k",
    "spec_bundle_parts": {"spec": "sha256:s", "dependency_code": "sha256:d"},
    "gate_versions": {"verifier": "v@1"},
    "assets": [],
    "drivers": [],
    "indirect_code": {},
    "testing_hash": "sha256:e",
}

LOOP = {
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
    "verification_report": make_v("pass"),
    "surface_report": {"ok": True, "findings": []},
}


def header(log):
    return (
        "import json\n"
        "LOG = " + repr(str(log)) + "\n"
        "def _log(name, payload):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(json.dumps({'name': name, 'payload': payload}, default=str) + '\\n')\n"
    )


def write_module(repo_root, slug, source):
    module = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(source)


def build_repo(tmp_path, hit_overall):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    log.write_text("")
    h = header(log)

    comp = repo_root / "specs" / "components" / "foo"
    (comp / "requirements").mkdir(parents=True)
    (comp / "acceptance").mkdir(parents=True)
    (comp / "component.md").write_text(
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n\n# Foo\n"
    )
    (comp / "requirements" / "R-FOO-001.md").write_text(
        "# R-FOO-001\n\n**R-FOO-001** — foo MUST work.\n"
    )
    (comp / "acceptance" / "AC-FOO-001.md").write_text(
        "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: generated-test\n"
    )

    hit = {
        "hit": True,
        "reason": None,
        "verification_report": make_v(hit_overall),
        "license_scan": L,
        "secret_scan": S,
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
        "notes": [],
    }

    write_module(repo_root, "provenance-checker", h + (
        "import types\n"
        "KEY = " + repr(KEY) + "\n"
        "HIT = " + repr(hit) + "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key', [component_id, str(repo_root)])\n"
        "    return None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key', [component_id, str(repo_root)])\n"
        "    return types.SimpleNamespace(**KEY)\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance', {'component_id': component_id, 'spec_bundle_hash': spec_bundle_hash,\n"
        "         'gate_versions': gate_versions, 'repo_root': str(repo_root), 'spec_bundle_parts': spec_bundle_parts})\n"
        "    return dict(HIT)\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance', [component_id])\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None, 'written_at': None}\n"
    ))

    write_module(repo_root, "spec-bundle-assembler", h + (
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble', [component_id, mode])\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:k', 'spec': '', 'interface': '',\n"
        "            'constraints': '', 'dependency_interfaces': {}, 'dependency_context': {}, 'dependency_usage': {},\n"
        "            'vars': {}, 'glossary': '', 'hint_code': None,\n"
        "            'spec_bundle_parts': {'spec': 'sha256:s', 'dependency_code': 'sha256:d'},\n"
        "            'indirect_code': {}, 'testing_hash': 'sha256:e'}\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion', [component_id, criterion_id])\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',\n"
        "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
        "            'dependency_interfaces': {}, 'testing': '', 'fixtures': {}}\n"
        "def criterion_headers(component_id, repo_root):\n"
        "    _log('criterion_headers', [component_id])\n"
        "    return {}\n"
    ))

    write_module(repo_root, "generation-loop", h + (
        "LOOP = " + repr(LOOP) + "\n"
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "    'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file', 'missing_asset', 'malformed_layout')\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False, on_attempt=None):\n"
        "    _log('run_attempts', {'component_id': component_id, 'model': model, 'mode': mode,\n"
        "         'max_attempts': max_attempts})\n"
        "    return dict(LOOP)\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures', [model, seed])\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n"
    ))

    write_module(repo_root, "provenance-tracker", h + (
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record', [component_id, spec_bundle_hash])\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-aaaaaa', 'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': {}, 'verification': None}\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
        "                    rerun_on_env_drift=False, rerun=None):\n"
        "    _log('check_readiness', [])\n"
        "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
        "            'secret_scan': None, 'not_ready_reasons': [], 'notes': []}\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    _log('last_requirement_failures', [component_id])\n"
        "    return []\n"
    ))

    write_module(repo_root, "verifier-orchestrator", h + (
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "V = " + repr(make_v("pass")) + "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):\n"
        "    _log('verify', [component_id, mutate])\n"
        "    return dict(V)\n"
    ))

    write_module(repo_root, "license-scanner", h + (
        "L = " + repr(L) + "\n"
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan', [component_id])\n"
        "    return dict(L)\n"
        "def gate_version(repo_root):\n"
        "    return 'ls@1'\n"
    ))

    write_module(repo_root, "secret-scanner", h + (
        "S = " + repr(S) + "\n"
        "def scan(repo_root):\n"
        "    _log('secret_scan', [])\n"
        "    return dict(S)\n"
        "def scan_files(paths, repo_root=None):\n"
        "    _log('secret_scan_files', [])\n"
        "    d = dict(S)\n"
        "    d['scope'] = 'precommit'\n"
        "    return d\n"
        "def gate_version(repo_root):\n"
        "    return 'ss@1'\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    ))

    write_module(repo_root, "provenance-writer", h + (
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance', [component_id])\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance', [component_id])\n"
        "    return None\n"
        "def code_files(component_id, repo_root):\n"
        "    _log('code_files', [component_id])\n"
        "    return {}\n"
    ))

    write_module(repo_root, "spec-reviewer", h + (
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions', [component_id])\n"
        "    return []\n"
        "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        "    _log('check', [])\n"
        "    return {'targets': targets, 'criteria_checked': [], 'findings': [], 'gaps': [], 'writable': {},\n"
        "            'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    def judge(term, local_text, glossary_text):\n"
        "        return None\n"
        "    return judge\n"
        "def main(argv=None):\n"
        "    return 0\n"
    ))

    return repo_root, log


def read_log(log):
    return [json.loads(line) for line in log.read_text().splitlines() if line.strip()]


def test_passing_hit_short_circuits(tmp_path):
    repo_root, log = build_repo(tmp_path, "pass")

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    calls = read_log(log)
    names = [c["name"] for c in calls]
    assert "check_provenance" in names, names
    assert names.count("check_provenance") == 1, names
    idx = names.index("check_provenance")
    cp = calls[idx]["payload"]
    assert cp["spec_bundle_hash"] == "sha256:k"
    assert cp["gate_versions"] == {"verifier": "v@1"}
    assert names[idx + 1:] == [], names

    assert field(result, "provenance_hit") is True
    assert field(result, "blocked") is False
    assert field(result, "verification") == make_v("pass")


def test_hit_with_failed_report_proceeds_as_miss(tmp_path):
    repo_root, log = build_repo(tmp_path, "fail")

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    names = [c["name"] for c in read_log(log)]
    assert names.count("run_attempts") == 1, names
    assert field(result, "provenance_hit") is False