# hotdocs-criterion: sha256:95be728d29b2a754efa4ee43c1a3e80675c544da08de6be724ba768841842359
import json
from pathlib import Path

import component_gate_runner


CONTRADICTIONS = [{"criterion_id": "AC-FOO-001", "missing": "two vs three"}]


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


VERIFICATION_REPORT = {
    "component_id": "comp-foo",
    "criteria": [
        {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "generated-test", "result": "pass"}
    ],
    "requirement_results": {"R-FOO-001": "pass"},
    "interface_drift": False,
    "interface_drift_findings": [],
    "mutation_score": 0.92,
    "mutation_error": None,
    "mutation_threshold": 0.8,
    "mutation_mutants": 25,
    "mutation_killed": 23,
    "mutation_survivors": [],
    "assets": [],
    "drivers": [],
    "overall": "pass",
}

LICENSE_SCAN = {
    "component_id": "comp-foo",
    "gate_version": "license_scanner@4.0.0-no-reference-corpus",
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

SECRET_SCAN = {
    "scope": "full",
    "gate_version": "secret_scanner@4.0.0+detect-secrets.1.5.0",
    "flagged": False,
    "matches": [],
    "allowed": [],
    "digests": [],
    "unused_allowlist_entries": [],
    "notified": False,
    "notification_delivery_error": None,
    "cache_hit": False,
}

GENERATION_RESULT = {
    "component_id": "comp-foo",
    "spec_bundle_hash": "sha256:abc",
    "model": "m",
    "prompt_version": "v1",
    "cache_hit": False,
    "files": {"foo.py": "X = 1\n"},
    "model_call_error": None,
    "refused": None,
    "retry_feedback": None,
    "mode": "single",
    "transcript_sha256": None,
    "turns": 1,
    "tool_calls": 0,
    "isolation": None,
}

ATTEMPT = {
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

LOOP_RESULT = {
    "passed": True,
    "stop_reason": "passed",
    "attempts": [ATTEMPT],
    "generation_result": GENERATION_RESULT,
    "verification_report": VERIFICATION_REPORT,
    "surface_report": {"ok": True, "findings": []},
}

CHECK_RESULT = {
    "hit": False,
    "reason": "no manifest",
    "verification_report": None,
    "license_scan": None,
    "secret_scan": None,
    "environment_changes": [],
    "environment_error": None,
    "code_changes": [],
}

SPEC_BUNDLE = {
    "component_id": "comp-foo",
    "spec_bundle_hash": "sha256:abc",
    "spec": "spec",
    "interface": "interface",
    "constraints": "",
    "dependency_interfaces": {},
    "dependency_context": {},
    "dependency_usage": {},
    "vars": {},
    "glossary": "",
    "hint_code": None,
    "spec_bundle_parts": {"spec": "sha256:s", "dependency_code": "sha256:d"},
}

REVIEW_REPORT = {
    "targets": ["comp-foo"],
    "criteria_checked": [],
    "findings": [],
    "gaps": [],
    "writable": {},
    "lint_findings": [],
    "proposals": [],
    "cached": [],
    "degraded": False,
}


def header(log):
    return (
        "import json\n"
        "LOG = " + repr(str(log)) + "\n"
        "\n"
        "def _log(name):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps({'fn': name}) + '\\n')\n"
        "\n"
    )


def write_module(repo_root, slug, source):
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (slug.replace("-", "_") + ".py")).write_text(source, encoding="utf-8")


def build_repo(root, contradictions_mode):
    repo_root = root
    repo_root.mkdir(parents=True, exist_ok=True)
    log = repo_root.parent / (repo_root.name + "-calls.log")
    if log.exists():
        log.unlink()
    log.write_text("", encoding="utf-8")

    comp_dir = repo_root / "specs" / "components" / "foo"
    comp_dir.mkdir(parents=True, exist_ok=True)
    (comp_dir / "component.md").write_text(
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Foo\n",
        encoding="utf-8",
    )

    h = header(log)

    write_module(
        repo_root,
        "provenance-checker",
        h
        + "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:abc'\n"
        "        self.spec_bundle_parts = {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}\n"
        "        self.gate_versions = {'compiler': 'c@1', 'generated_test': 'g@1', 'verifier': 'v@1', "
        "'license_scanner': 'l@1', 'secret_scanner': 's@1', 'generator': 'gen@1+v1'}\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('provenance_checker.current_sealed_key')\n"
        "    return None\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('provenance_checker.current_provenance_key')\n"
        "    return _Key()\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('provenance_checker.check_provenance')\n"
        "    return " + repr(CHECK_RESULT) + "\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('provenance_checker.check_sealed_provenance')\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None, "
        "'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None, 'written_at': None}\n",
    )

    write_module(
        repo_root,
        "spec-bundle-assembler",
        h
        + "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('spec_bundle_assembler.assemble')\n"
        "    return " + repr(SPEC_BUNDLE) + "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('spec_bundle_assembler.assemble_criterion')\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': 'R-FOO-001', "
        "'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '', "
        "'dependency_interfaces': {}, 'testing': '', 'fixtures': {}}\n",
    )

    write_module(
        repo_root,
        "generation-loop",
        h
        + "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response', "
        "'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file', 'missing_asset', 'malformed_layout')\n"
        "\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3, "
        "retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False, on_attempt=None):\n"
        "    _log('generation_loop.run_attempts')\n"
        "    return " + repr(LOOP_RESULT) + "\n"
        "\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('generation_loop.make_closures')\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': ''}\n"
        "    return (test_author, judge)\n",
    )

    write_module(
        repo_root,
        "provenance-tracker",
        h
        + "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('provenance_tracker.write_attempt_record')\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-a', 'component_id': component_id, "
        "'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash, "
        "'generation': {}, 'verification': None}\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *, "
        "rerun_on_env_drift=False, rerun=None):\n"
        "    _log('provenance_tracker.check_readiness')\n"
        "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {}, "
        "'secret_scan': None, 'not_ready_reasons': []}\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    _log('provenance_tracker.last_requirement_failures')\n"
        "    return []\n",
    )

    write_module(
        repo_root,
        "verifier-orchestrator",
        h
        + "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verifier_orchestrator.verify')\n"
        "    return " + repr(VERIFICATION_REPORT) + "\n",
    )

    write_module(
        repo_root,
        "license-scanner",
        h
        + "def scan(component_id, repo_root):\n"
        "    _log('license_scanner.scan')\n"
        "    return " + repr(LICENSE_SCAN) + "\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    _log('license_scanner.gate_version')\n"
        "    return 'license_scanner@4.0.0-no-reference-corpus'\n",
    )

    write_module(
        repo_root,
        "secret-scanner",
        h
        + "def scan(repo_root):\n"
        "    _log('secret_scanner.scan')\n"
        "    return " + repr(SECRET_SCAN) + "\n"
        "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    _log('secret_scanner.scan_files')\n"
        "    return " + repr(SECRET_SCAN) + "\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    _log('secret_scanner.gate_version')\n"
        "    return 'secret_scanner@4.0.0+detect-secrets.1.5.0'\n"
        "\n"
        "def propose(repo_root):\n"
        "    _log('secret_scanner.propose')\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n",
    )

    write_module(
        repo_root,
        "provenance-writer",
        h
        + "class InvalidSealedInputError(Exception):\n"
        "    pass\n"
        "\n"
        "class MissingInputError(Exception):\n"
        "    pass\n"
        "\n"
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('provenance_writer.write_provenance')\n"
        "    return None\n"
        "\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('provenance_writer.write_sealed_provenance')\n"
        "    return None\n"
        "\n"
        "def code_files(component_id, repo_root):\n"
        "    _log('provenance_writer.code_files')\n"
        "    return {}\n",
    )

    if contradictions_mode == "raise":
        oc_body = (
            "def open_contradictions(component_id, repo_root):\n"
            "    _log('spec_reviewer.open_contradictions')\n"
            "    raise RuntimeError('x')\n"
        )
    else:
        oc_body = (
            "def open_contradictions(component_id, repo_root):\n"
            "    _log('spec_reviewer.open_contradictions')\n"
            "    return " + repr(CONTRADICTIONS) + "\n"
        )

    write_module(
        repo_root,
        "spec-reviewer",
        h
        + "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        "    _log('spec_reviewer.check')\n"
        "    return " + repr(REVIEW_REPORT) + "\n"
        "\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    _log('spec_reviewer.glossary_judge')\n"
        "    def judge(term, local_text, glossary_text):\n"
        "        return None\n"
        "    return judge\n"
        "\n"
        + oc_body
        + "\n"
        "def main(argv=None):\n"
        "    _log('spec_reviewer.main')\n"
        "    return 0\n",
    )

    return repo_root, log


def read_calls(log):
    calls = []
    for line in log.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            calls.append(json.loads(line)["fn"])
    return calls


FORBIDDEN = [
    "spec_bundle_assembler.assemble",
    "generation_loop.run_attempts",
    "verifier_orchestrator.verify",
    "license_scanner.scan",
    "secret_scanner.scan",
    "provenance_writer.write_provenance",
]


def test_contradiction_blocks_without_allow_gaps(tmp_path):
    repo_root, log = build_repo(tmp_path / "blocked", "list")
    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    assert field(result, "blocked") is True
    assert field(result, "block_reason") == "spec_contradiction"
    assert field(result, "contradictions") == CONTRADICTIONS

    calls = read_calls(log)
    assert "spec_reviewer.open_contradictions" in calls
    for name in FORBIDDEN:
        assert name not in calls, name + " was called: " + repr(calls)


def test_main_prints_contradiction_and_returns_1(tmp_path, capsys):
    repo_root, log = build_repo(tmp_path / "cli", "list")
    capsys.readouterr()
    code = component_gate_runner.main(
        ["generate", "comp-foo", "--model=m", "--repo-root", str(repo_root)]
    )
    captured = capsys.readouterr()
    text = captured.out + captured.err

    assert code == 1
    assert "spec_contradiction" in text
    assert "AC-FOO-001: contradiction: two vs three" in text


def test_allow_gaps_goes_on(tmp_path):
    repo_root, log = build_repo(tmp_path / "gaps", "list")
    result = component_gate_runner.run_component_gates(
        "comp-foo", repo_root, "m", allow_gaps=True
    )

    calls = read_calls(log)
    assert calls.count("generation_loop.run_attempts") == 1
    assert field(result, "contradictions") == CONTRADICTIONS


def test_raising_open_contradictions_goes_on(tmp_path):
    repo_root, log = build_repo(tmp_path / "raises", "raise")
    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    calls = read_calls(log)
    assert "spec_reviewer.open_contradictions" in calls
    assert calls.count("generation_loop.run_attempts") == 1
    assert field(result, "contradictions") == []