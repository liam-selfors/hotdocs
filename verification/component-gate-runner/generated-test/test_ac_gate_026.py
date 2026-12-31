# hotdocs-criterion: sha256:d01e4127e17d811035719d58d16eb2056849637a1a1c50dd84b26fc776baaab0
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


COMMON_HEADER = (
    "import json\n"
    "import sys\n"
    "\n"
    "def _log(fn, **kw):\n"
    "    rec = {'fn': fn}\n"
    "    rec.update(kw)\n"
    "    with open(LOG, 'a') as f:\n"
    "        f.write(json.dumps(rec, default=repr) + '\\n')\n"
    "\n"
)


def V(component_id="comp-foo", **over):
    report = {
        "component_id": component_id,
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
    report.update(over)
    return report


def L(component_id="comp-foo"):
    return {
        "component_id": component_id,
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


def S():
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


def failing(cid, rid, origin, message):
    return {
        "id": cid,
        "covers": rid,
        "kind": "generated-test",
        "result": "fail",
        "failure_detail": {"message": message, "expected": "x", "actual": "y"},
        "failure_origin": origin,
    }


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def component_md(slug, deps):
    return (
        "---\n"
        "id: comp-" + slug + "\n"
        "title: " + slug.capitalize() + "\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: [" + ", ".join(deps) + "]\n"
        "---\n"
        "\n"
        "# " + slug + "\n"
    )


def build_repo(tmp_path, report, manifest_indirect):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    log.write_text("")
    log_line = "LOG = " + repr(str(log)) + "\n"
    header = log_line + COMMON_HEADER

    # spec corpus: foo -> bar -> baz
    write(repo_root / "specs" / "components" / "foo" / "component.md",
          component_md("foo", ["comp-bar"]))
    write(repo_root / "specs" / "components" / "bar" / "component.md",
          component_md("bar", ["comp-baz"]))
    write(repo_root / "specs" / "components" / "baz" / "component.md",
          component_md("baz", []))

    # committed manifest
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
        "testing_hash": "sha256:t",
        "indirect_code": manifest_indirect,
    }
    write(repo_root / "gen" / "foo" / ".provenance.json", json.dumps(manifest))

    key = {
        "spec_bundle_hash": "sha256:h",
        "spec_bundle_parts": {"spec": "sha256:s", "dependency_code": "sha256:d"},
        "gate_versions": {"verifier": "v@1"},
        "assets": [],
        "drivers": [],
        "indirect_code": {"baz": "sha256:new"},
        "testing_hash": "sha256:t",
    }
    hit = {
        "hit": True,
        "reason": None,
        "verification_report": V(),
        "license_scan": L(),
        "secret_scan": S(),
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
        "notes": [],
    }

    write(repo_root / "gen" / "provenance-checker" / "provenance_checker.py", header + (
        "KEY = " + repr(key) + "\n"
        "HIT = " + repr(hit) + "\n"
        "\n"
        "class _Obj:\n"
        "    def __init__(self, d):\n"
        "        self.__dict__.update(d)\n"
        "    def __getitem__(self, k):\n"
        "        return getattr(self, k)\n"
        "    def get(self, k, d=None):\n"
        "        return getattr(self, k, d)\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key', component_id=component_id)\n"
        "    return None\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key', component_id=component_id)\n"
        "    return _Obj(json.loads(json.dumps(KEY)))\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance', component_id=component_id)\n"
        "    return json.loads(json.dumps(HIT))\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance', component_id=component_id)\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None,\n"
        "            'written_at': None}\n"
    ))

    write(repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py", header + (
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble', component_id=component_id, mode=mode)\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:h', 'spec': '',\n"
        "            'interface': '', 'constraints': '', 'dependency_interfaces': {},\n"
        "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
        "            'hint_code': None,\n"
        "            'spec_bundle_parts': {'spec': 'sha256:s', 'dependency_code': 'sha256:d'},\n"
        "            'indirect_code': {'baz': 'sha256:new'}, 'testing_hash': 'sha256:t'}\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion', component_id=component_id, criterion_id=criterion_id)\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',\n"
        "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
        "            'dependency_interfaces': {}, 'testing': '', 'fixtures': {}}\n"
        "\n"
        "def criterion_headers(component_id, repo_root):\n"
        "    _log('criterion_headers', component_id=component_id)\n"
        "    return {}\n"
    ))

    loop_result = {
        "passed": True,
        "stop_reason": "passed",
        "attempts": [{
            "number": 1, "outcome": "passed", "retry_feedback": [],
            "error_category": None, "surface_ok": True, "overall": "pass",
            "failed_requirements": [], "transcript_sha256": None,
            "reauthored_tests": [],
        }],
        "generation_result": {
            "component_id": "comp-foo", "spec_bundle_hash": "sha256:h", "model": "m",
            "prompt_version": "v1", "cache_hit": False, "files": {"foo.py": "x = 1\n"},
            "model_call_error": None, "refused": None, "retry_feedback": None,
            "mode": "single", "transcript_sha256": None, "turns": 1, "tool_calls": 0,
            "isolation": None,
        },
        "verification_report": V(),
        "surface_report": {"ok": True, "findings": []},
    }

    write(repo_root / "gen" / "generation-loop" / "generation_loop.py", header + (
        "LOOP = " + repr(loop_result) + "\n"
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
        "    sys.stderr.write('stand-in: run_attempts called\\n')\n"
        "    sys.stderr.flush()\n"
        "    _log('run_attempts', component_id=component_id, model=model)\n"
        "    return json.loads(json.dumps(LOOP))\n"
        "\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures', model=model, seed=seed)\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n"
    ))

    write(repo_root / "gen" / "provenance-tracker" / "provenance_tracker.py", header + (
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record', component_id=component_id)\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-aaaaaa', 'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': {}, 'verification': None}\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
        "                    rerun_on_env_drift=False, rerun=None):\n"
        "    _log('check_readiness')\n"
        "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
        "            'secret_scan': None, 'not_ready_reasons': [], 'notes': []}\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    _log('last_requirement_failures', component_id=component_id)\n"
        "    return []\n"
    ))

    write(repo_root / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py", header + (
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "REPORT = " + repr(report) + "\n"
        "\n"
        "def verify(*args, **kwargs):\n"
        "    _log('verify', args=[str(a) for a in args],\n"
        "         kwargs=dict((k, repr(v)) for k, v in kwargs.items()))\n"
        "    return json.loads(json.dumps(REPORT))\n"
    ))

    write(repo_root / "gen" / "license-scanner" / "license_scanner.py", header + (
        "L = " + repr(L()) + "\n"
        "\n"
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan', component_id=component_id)\n"
        "    return json.loads(json.dumps(L))\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'ls@1'\n"
    ))

    write(repo_root / "gen" / "secret-scanner" / "secret_scanner.py", header + (
        "S = " + repr(S()) + "\n"
        "\n"
        "def scan(repo_root):\n"
        "    _log('secret_scan')\n"
        "    return json.loads(json.dumps(S))\n"
        "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    _log('secret_scan_files')\n"
        "    r = json.loads(json.dumps(S))\n"
        "    r['scope'] = 'precommit'\n"
        "    return r\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'ss@1'\n"
        "\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    ))

    write(repo_root / "gen" / "provenance-writer" / "provenance_writer.py", header + (
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance', component_id=component_id, inputs=inputs)\n"
        "    return None\n"
        "\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance', component_id=component_id, inputs=inputs)\n"
        "    return None\n"
        "\n"
        "def code_files(component_id, repo_root):\n"
        "    _log('code_files', component_id=component_id)\n"
        "    return {}\n"
    ))

    write(repo_root / "gen" / "spec-reviewer" / "spec_reviewer.py", header + (
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions', component_id=component_id)\n"
        "    return []\n"
        "\n"
        "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        "    _log('check')\n"
        "    return {'targets': targets, 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
        "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
        "\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    def judge(term, local_text, glossary_text):\n"
        "        return None\n"
        "    return judge\n"
        "\n"
        "def main(argv=None):\n"
        "    return 0\n"
    ))

    return repo_root, log


def calls(log, fn=None):
    out = []
    for line in log.read_text().splitlines():
        if line.strip():
            rec = json.loads(line)
            if fn is None or rec["fn"] == fn:
                out.append(rec)
    return out


CAUSE_LINE = ("comp-foo: baz, reached through bar, changed its code since the record; "
              "running its committed tests")
REGEN_LINE = "comp-foo: 2 tests fail after baz changed; regenerating"


def two_fail_report():
    return V(
        overall="fail",
        criteria=[
            failing("AC-FOO-001", "R-FOO-001", "implementation", "first failed"),
            failing("AC-FOO-002", "R-FOO-002", "implementation", "second failed"),
        ],
        requirement_results={"R-FOO-001": "fail", "R-FOO-002": "fail"},
    )


def test_pass_refreshes_record(tmp_path, capsys):
    repo_root, log = build_repo(tmp_path, V(), {"baz": "sha256:old"})

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")
    err = capsys.readouterr().err

    verifies = calls(log, "verify")
    assert len(verifies) == 1
    v = verifies[0]
    assert v["args"][0] == "comp-foo"
    assert len(v["args"]) <= 2
    assert "judge" not in v["kwargs"]
    assert "test_author" not in v["kwargs"]
    assert v["kwargs"].get("mutate") == "False"
    assert set(v["kwargs"]) <= {"mutate", "component_id", "repo_root"}

    assert calls(log, "run_attempts") == []
    assert calls(log, "make_closures") == []

    writes = calls(log, "write_provenance")
    assert len(writes) == 1
    assert writes[0]["inputs"]["indirect_code"] == {"baz": "sha256:new"}

    assert field(result, "reverified") is True
    assert field(result, "miss_reason") == "indirect dependency code differs"
    assert CAUSE_LINE in err.splitlines()


def test_implementation_failures_regenerate(tmp_path, capsys):
    repo_root, log = build_repo(tmp_path, two_fail_report(), {"baz": "sha256:old"})

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")
    err_lines = capsys.readouterr().err.splitlines()

    assert REGEN_LINE in err_lines
    marker = "stand-in: run_attempts called"
    assert marker in err_lines
    assert err_lines.index(REGEN_LINE) < err_lines.index(marker)
    assert len(calls(log, "run_attempts")) == 1
    assert REGEN_LINE in list(field(result, "notes"))


def test_reverify_only_refuses(tmp_path, capsys):
    repo_root, log = build_repo(tmp_path, two_fail_report(), {"baz": "sha256:old"})

    result = component_gate_runner.run_component_gates(
        "comp-foo", repo_root, None, reverify_only=True)
    capsys.readouterr()

    assert field(result, "blocked") is True
    assert field(result, "block_reason") == "reverify_refused"
    assert field(result, "miss_reason") == "indirect dependency code differs: 2 tests fail"
    assert calls(log, "write_provenance") == []
    assert calls(log, "run_attempts") == []


def test_environment_failure_blocks(tmp_path, capsys):
    report = V(
        overall="fail",
        criteria=[failing("AC-FOO-001", "R-FOO-001", "environment", "node not found")],
        requirement_results={"R-FOO-001": "fail"},
    )
    repo_root, log = build_repo(tmp_path, report, {"baz": "sha256:old"})

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")
    capsys.readouterr()

    assert field(result, "blocked") is True
    assert field(result, "block_reason") == "environment_failed"
    assert field(result, "miss_reason") == (
        "indirect dependency code differs: tests fail in this environment (node not found)")
    assert calls(log, "run_attempts") == []


def test_equal_indirect_code_is_a_hit(tmp_path, capsys):
    repo_root, log = build_repo(tmp_path, V(), {"baz": "sha256:new"})

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")
    capsys.readouterr()

    assert field(result, "provenance_hit") is True
    assert calls(log, "verify") == []