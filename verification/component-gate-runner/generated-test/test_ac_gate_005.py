# hotdocs-criterion: sha256:0da80d95677c2a4fe173923f5197b50fa1628da72a3b9809fffe0a33121378eb
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


LICENSE_RESULT = {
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

SECRET_RESULT = {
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


HEADER = (
    "import json\n"
    "def _log(fn, **kw):\n"
    "    with open(LOG, 'a') as f:\n"
    "        f.write(json.dumps({'fn': fn, 'args': dict((k, str(v)) for k, v in kw.items())}) + '\\n')\n"
)


def _provenance_checker_src(hit):
    return (
        "HIT = " + repr(hit) + "\n"
        "LICENSE_RESULT = " + repr(LICENSE_RESULT) + "\n"
        "SECRET_RESULT = " + repr(SECRET_RESULT) + "\n"
        "VERIFICATION_REPORT = " + repr(VERIFICATION_REPORT) + "\n"
        "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:abc'\n"
        "        self.spec_bundle_parts = {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}\n"
        "        self.gate_versions = {'compiler': 'criterion-compiler@1.0.0',\n"
        "            'generated_test': 'generated_test@1.0.0',\n"
        "            'verifier': 'verifier-orchestrator@5.0.0',\n"
        "            'license_scanner': 'license_scanner@4.0.0-no-reference-corpus',\n"
        "            'secret_scanner': 'secret_scanner@4.0.0+detect-secrets.1.5.0',\n"
        "            'generator': 'generator@3.0.0+v11'}\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('provenance_checker.current_sealed_key', component_id=component_id, repo_root=repo_root)\n"
        "    return None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('provenance_checker.current_provenance_key', component_id=component_id, repo_root=repo_root)\n"
        "    return _Key()\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('provenance_checker.check_provenance', component_id=component_id, repo_root=repo_root)\n"
        "    if HIT:\n"
        "        return {'hit': True, 'reason': None, 'verification_report': VERIFICATION_REPORT,\n"
        "                'license_scan': LICENSE_RESULT, 'secret_scan': SECRET_RESULT,\n"
        "                'environment_changes': [], 'environment_error': None, 'code_changes': []}\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None,\n"
        "            'environment_changes': [], 'environment_error': None, 'code_changes': []}\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('provenance_checker.check_sealed_provenance', component_id=component_id, repo_root=repo_root)\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None,\n"
        "            'source_hash': None, 'written_at': None}\n"
    )


ASSEMBLER_SRC = (
    "class PreconditionFailure(Exception):\n"
    "    pass\n"
    "def assemble(component_id, repo_root, mode='cold'):\n"
    "    _log('spec_bundle_assembler.assemble', component_id=component_id, repo_root=repo_root, mode=mode)\n"
    "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:abc', 'spec': '',\n"
    "            'interface': '', 'constraints': '', 'dependency_interfaces': {},\n"
    "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
    "            'hint_code': None, 'spec_bundle_parts': {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}}\n"
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    _log('spec_bundle_assembler.assemble_criterion', component_id=component_id)\n"
    "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',\n"
    "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
    "            'dependency_interfaces': {}, 'testing': ''}\n"
)

GENERATION_LOOP_SRC = (
    "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
    "    'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
    "    'missing_asset', 'malformed_layout')\n"
    "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
    "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
    "                 on_attempt=None):\n"
    "    _log('generation_loop.run_attempts', component_id=component_id, repo_root=repo_root)\n"
    "    gen = {'component_id': component_id, 'spec_bundle_hash': 'sha256:abc', 'model': model,\n"
    "           'prompt_version': 'v12', 'cache_hit': False, 'files': {},\n"
    "           'model_call_error': {'category': 'auth', 'message': 'bad key'}, 'refused': None,\n"
    "           'retry_feedback': None, 'mode': 'single', 'transcript_sha256': None,\n"
    "           'turns': 1, 'tool_calls': 0, 'isolation': None}\n"
    "    return {'passed': False, 'stop_reason': 'not_retried',\n"
    "            'attempts': [{'number': 1, 'outcome': 'generation_failed', 'retry_feedback': [],\n"
    "                          'error_category': 'auth', 'surface_ok': None, 'overall': None,\n"
    "                          'failed_requirements': [], 'transcript_sha256': None,\n"
    "                          'reauthored_tests': []}],\n"
    "            'generation_result': gen, 'verification_report': None, 'surface_report': None}\n"
    "def make_closures(model, seed, repo_root, llm_backend=None):\n"
    "    _log('generation_loop.make_closures', repo_root=repo_root)\n"
    "    def test_author(bundle):\n"
    "        return {'model_call_error': None, 'file': None}\n"
    "    def judge(bundle):\n"
    "        return {'result': 'pass', 'rationale': ''}\n"
    "    return (test_author, judge)\n"
)

TRACKER_SRC = (
    "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
    "    _log('provenance_tracker.write_attempt_record', component_id=component_id, repo_root=repo_root)\n"
    "    return {'attempt_id': '2026-01-01T00:00:00Z-a1b2c3', 'component_id': component_id,\n"
    "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
    "            'generation': {}, 'verification': None}\n"
    "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
    "                    rerun_on_env_drift=False, rerun=None):\n"
    "    _log('provenance_tracker.check_readiness', repo_root=repo_root)\n"
    "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
    "            'secret_scan': None, 'not_ready_reasons': []}\n"
    "def last_requirement_failures(component_id, repo_root):\n"
    "    _log('provenance_tracker.last_requirement_failures', component_id=component_id)\n"
    "    return []\n"
)

VERIFIER_SRC = (
    "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
    "DEFAULT_TEST_TIMEOUT = 300.0\n"
    "VERIFICATION_REPORT = " + repr(VERIFICATION_REPORT) + "\n"
    "def verify(component_id, repo_root, judge=None, test_author=None):\n"
    "    _log('verifier_orchestrator.verify', component_id=component_id, repo_root=repo_root)\n"
    "    return dict(VERIFICATION_REPORT)\n"
)

LICENSE_SRC = (
    "LICENSE_RESULT = " + repr(LICENSE_RESULT) + "\n"
    "def scan(component_id, repo_root):\n"
    "    _log('license_scanner.scan', component_id=component_id, repo_root=repo_root)\n"
    "    return dict(LICENSE_RESULT)\n"
    "def gate_version(repo_root):\n"
    "    return LICENSE_RESULT['gate_version']\n"
)

SECRET_SRC = (
    "SECRET_RESULT = " + repr(SECRET_RESULT) + "\n"
    "class AllowlistInvalidError(Exception):\n"
    "    pass\n"
    "def scan(repo_root):\n"
    "    _log('secret_scanner.scan', repo_root=repo_root)\n"
    "    return dict(SECRET_RESULT)\n"
    "def scan_files(paths, repo_root=None):\n"
    "    _log('secret_scanner.scan_files', repo_root=repo_root)\n"
    "    r = dict(SECRET_RESULT)\n"
    "    r['scope'] = 'precommit'\n"
    "    return r\n"
    "def gate_version(repo_root):\n"
    "    return SECRET_RESULT['gate_version']\n"
    "def propose(repo_root):\n"
    "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
)

WRITER_SRC = (
    "class MissingInputError(Exception):\n"
    "    pass\n"
    "class InvalidSealedInputError(Exception):\n"
    "    pass\n"
    "def write_provenance(component_id, inputs, repo_root):\n"
    "    _log('provenance_writer.write_provenance', component_id=component_id, repo_root=repo_root)\n"
    "    return None\n"
    "def write_sealed_provenance(component_id, inputs, repo_root):\n"
    "    _log('provenance_writer.write_sealed_provenance', component_id=component_id, repo_root=repo_root)\n"
    "    return None\n"
    "def code_files(component_id, repo_root):\n"
    "    return {}\n"
)

REVIEWER_SRC = (
    "def open_contradictions(component_id, repo_root):\n"
    "    _log('spec_reviewer.open_contradictions', component_id=component_id, repo_root=repo_root)\n"
    "    return []\n"
    "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
    "    return {'targets': targets, 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
    "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
    "def glossary_judge(model, llm_backend=None):\n"
    "    def judge(term, local_text, glossary_text):\n"
    "        return None\n"
    "    return judge\n"
    "def main(argv=None):\n"
    "    return 0\n"
)


def _setup(repo_root, hit):
    log = repo_root / "calls.log"
    log.write_text("")
    head = "LOG = " + repr(str(log)) + "\n" + HEADER
    fakes = {
        "provenance-checker": _provenance_checker_src(hit),
        "spec-bundle-assembler": ASSEMBLER_SRC,
        "generation-loop": GENERATION_LOOP_SRC,
        "provenance-tracker": TRACKER_SRC,
        "verifier-orchestrator": VERIFIER_SRC,
        "license-scanner": LICENSE_SRC,
        "secret-scanner": SECRET_SRC,
        "provenance-writer": WRITER_SRC,
        "spec-reviewer": REVIEWER_SRC,
    }
    for slug, src in fakes.items():
        d = repo_root / "gen" / slug
        d.mkdir(parents=True, exist_ok=True)
        (d / (slug.replace("-", "_") + ".py")).write_text(head + src)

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
        "---\n\n"
        "# Foo\n"
    )
    (comp / "requirements" / "R-FOO-001.md").write_text(
        "# R-FOO-001\n\n**R-FOO-001** — Foo MUST work.\n"
    )
    (comp / "acceptance" / "AC-FOO-001.md").write_text(
        "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: generated-test\n\n"
        "```gherkin\nGiven foo\nWhen it runs\nThen it works\n```\n"
    )
    return log


def _calls(log):
    out = []
    for line in log.read_text().splitlines():
        line = line.strip()
        if line:
            out.append(json.loads(line))
    return out


def test_miss_with_generation_failed_invokes_both_scanners(tmp_path):
    repo_root = Path(tmp_path)
    log = _setup(repo_root, hit=False)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m1")

    calls = _calls(log)
    names = [c["fn"] for c in calls]
    assert "generation_loop.run_attempts" in names

    license_calls = [c for c in calls if c["fn"] == "license_scanner.scan"]
    secret_calls = [c for c in calls if c["fn"] == "secret_scanner.scan"]
    assert len(license_calls) == 1
    assert len(secret_calls) == 1
    assert license_calls[0]["args"]["component_id"] == "comp-foo"
    assert license_calls[0]["args"]["repo_root"] == str(repo_root)
    assert secret_calls[0]["args"]["repo_root"] == str(repo_root)

    assert field(result, "provenance_hit") is False
    assert field(result, "license_scan") == LICENSE_RESULT
    assert field(result, "secret_scan") == SECRET_RESULT


def test_short_circuiting_hit_calls_neither_scanner(tmp_path):
    repo_root = Path(tmp_path)
    log = _setup(repo_root, hit=True)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m1")

    names = [c["fn"] for c in _calls(log)]
    assert "provenance_checker.check_provenance" in names
    assert "license_scanner.scan" not in names
    assert "secret_scanner.scan" not in names
    assert "secret_scanner.scan_files" not in names
    assert field(result, "provenance_hit") is True