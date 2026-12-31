# hotdocs-criterion: sha256:34b42be2544a1764c4f12084e483d60c6b24984da8d3e0ba58b1900e975aade4
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


PRELUDE = (
    "import json\n"
    "\n"
    "class _D(dict):\n"
    "    def __getattr__(self, name):\n"
    "        try:\n"
    "            return self[name]\n"
    "        except KeyError:\n"
    "            raise AttributeError(name)\n"
    "\n"
    "def _log(name, **kw):\n"
    "    with open(LOG, 'a') as f:\n"
    "        f.write(json.dumps({'name': name, 'args': {k: repr(v) for k, v in kw.items()}}) + '\\n')\n"
    "\n"
    "def _V(cid, overall='pass'):\n"
    "    return _D(component_id=cid, criteria=[], requirement_results={},\n"
    "              interface_drift=False, interface_drift_findings=[],\n"
    "              mutation_score=1.0, mutation_error=None, mutation_threshold=0.8,\n"
    "              mutation_mutants=10, mutation_killed=10, mutation_survivors=[],\n"
    "              assets=[], drivers=[], containment='contained by the caller',\n"
    "              overall=overall)\n"
    "\n"
    "def _L(cid):\n"
    "    return _D(component_id=cid, gate_version='ls@1', evaluated=False,\n"
    "              reason='no-reference-corpus', similarity_score=None,\n"
    "              block_threshold=None, blocked=False, matches=[], notified=False,\n"
    "              notification_delivery_error=None, cache_hit=False)\n"
    "\n"
    "def _S():\n"
    "    return _D(scope='full', gate_version='ss@1', flagged=False, matches=[],\n"
    "              allowed=[], digests=[], unused_allowlist_entries=[], notified=False,\n"
    "              notification_delivery_error=None, cache_hit=False)\n"
    "\n"
)

PROVENANCE_CHECKER = (
    "def current_sealed_key(component_id, repo_root):\n"
    "    _log('current_sealed_key', component_id=component_id)\n"
    "    return None\n"
    "\n"
    "def current_provenance_key(component_id, repo_root):\n"
    "    _log('current_provenance_key', component_id=component_id)\n"
    "    return _D(spec_bundle_hash='sha256:h',\n"
    "              spec_bundle_parts={'spec': 'sha256:s', 'dependency_code': 'sha256:d'},\n"
    "              gate_versions={'verifier': 'v@1'}, assets=[], drivers=[],\n"
    "              indirect_code={}, testing_hash='sha256:e')\n"
    "\n"
    "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
    "    _log('check_provenance', component_id=component_id)\n"
    "    return _D(hit=False, reason=REASON, verification_report=None,\n"
    "              license_scan=None, secret_scan=None, environment_changes=[],\n"
    "              environment_error=None, code_changes=[], notes=list(NOTES))\n"
    "\n"
    "def check_sealed_provenance(component_id, repo_root):\n"
    "    _log('check_sealed_provenance', component_id=component_id)\n"
    "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed',\n"
    "            'verification_report': None, 'license_scan': None, 'secret_scan': None,\n"
    "            'owners': None, 'source_hash': None, 'written_at': None}\n"
)

SPEC_BUNDLE_ASSEMBLER = (
    "class PreconditionFailure(Exception):\n"
    "    pass\n"
    "\n"
    "def assemble(component_id, repo_root, mode='cold'):\n"
    "    _log('assemble', component_id=component_id, mode=mode)\n"
    "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:h',\n"
    "            'spec': '', 'interface': '', 'constraints': '',\n"
    "            'dependency_interfaces': {}, 'dependency_context': {},\n"
    "            'dependency_usage': {}, 'vars': {}, 'glossary': '', 'hint_code': None,\n"
    "            'spec_bundle_parts': {'spec': 'sha256:s', 'dependency_code': 'sha256:d'},\n"
    "            'indirect_code': {}, 'testing_hash': 'sha256:e'}\n"
    "\n"
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    _log('assemble_criterion', component_id=component_id)\n"
    "    return {'component_id': component_id, 'criterion_id': criterion_id,\n"
    "            'covers': '', 'criterion_text': '', 'requirement_text': '',\n"
    "            'interface': '', 'glossary': '', 'dependency_interfaces': {},\n"
    "            'testing': '', 'fixtures': {}}\n"
    "\n"
    "def criterion_headers(component_id, repo_root):\n"
    "    _log('criterion_headers', component_id=component_id)\n"
    "    return {}\n"
)

GENERATION_LOOP = (
    "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
    "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
    "                      'missing_asset', 'malformed_layout')\n"
    "\n"
    "def make_closures(model, seed, repo_root, llm_backend=None):\n"
    "    _log('make_closures', model=model, seed=seed)\n"
    "    def test_author(bundle):\n"
    "        return {'model_call_error': None, 'file': None}\n"
    "    def judge(bundle):\n"
    "        return {'result': 'pass', 'rationale': None}\n"
    "    return (test_author, judge)\n"
    "\n"
    "def run_attempts(component_id, bundle, repo_root, model, *, mode='single',\n"
    "                 max_attempts=3, retry_feedback=None, seed=0, llm_backend=None,\n"
    "                 allow_unisolated_exec=False, on_attempt=None):\n"
    "    _log('run_attempts', component_id=component_id, model=model)\n"
    "    gen = _D(component_id=component_id, spec_bundle_hash='sha256:h', model='m',\n"
    "             prompt_version='v1', cache_hit=False, files={'foo.py': 'x = 1\\n'},\n"
    "             model_call_error=None, refused=None, retry_feedback=None,\n"
    "             mode='single', transcript_sha256=None, turns=1, tool_calls=0,\n"
    "             isolation=None)\n"
    "    attempt = {'number': 1, 'outcome': 'passed', 'retry_feedback': [],\n"
    "               'error_category': None, 'surface_ok': True, 'overall': 'pass',\n"
    "               'failed_requirements': [], 'transcript_sha256': None,\n"
    "               'reauthored_tests': []}\n"
    "    return _D(passed=True, stop_reason='passed', attempts=[attempt],\n"
    "              generation_result=gen, verification_report=_V(component_id),\n"
    "              surface_report=_D(ok=True, findings=[]))\n"
)

PROVENANCE_TRACKER = (
    "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
    "    _log('write_attempt_record', component_id=component_id)\n"
    "    return {'attempt_id': '2026-01-01T00:00:00Z-a1', 'component_id': component_id,\n"
    "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
    "            'generation': {}, 'verification': None}\n"
    "\n"
    "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *, rerun_on_env_drift=False, rerun=None):\n"
    "    _log('check_readiness')\n"
    "    return {'scope': 'whole-corpus', 'ready': True, 'components': {},\n"
    "            'capabilities': {}, 'secret_scan': None, 'not_ready_reasons': [], 'notes': []}\n"
    "\n"
    "def last_requirement_failures(component_id, repo_root):\n"
    "    _log('last_requirement_failures')\n"
    "    return []\n"
    "\n"
    "def main(argv=None):\n"
    "    return 0\n"
)

VERIFIER_ORCHESTRATOR = (
    "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
    "DEFAULT_TEST_TIMEOUT = 300.0\n"
    "\n"
    "def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):\n"
    "    _log('verify', component_id=component_id, mutate=mutate)\n"
    "    return _V(component_id, VERIFY_OVERALL)\n"
)

LICENSE_SCANNER = (
    "def scan(component_id, repo_root):\n"
    "    _log('license_scanner.scan', component_id=component_id)\n"
    "    return _L(component_id)\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return 'ls@1'\n"
)

SECRET_SCANNER = (
    "def scan(repo_root):\n"
    "    _log('secret_scanner.scan')\n"
    "    return _S()\n"
    "\n"
    "def scan_files(paths, repo_root=None):\n"
    "    _log('secret_scanner.scan_files')\n"
    "    r = _S()\n"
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
    "    _log('write_provenance', component_id=component_id)\n"
    "    return None\n"
    "\n"
    "def write_sealed_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_sealed_provenance', component_id=component_id)\n"
    "    return None\n"
    "\n"
    "def code_files(component_id, repo_root):\n"
    "    _log('code_files', component_id=component_id)\n"
    "    return {}\n"
)

SPEC_REVIEWER = (
    "def open_contradictions(component_id, repo_root):\n"
    "    _log('open_contradictions', component_id=component_id)\n"
    "    return []\n"
    "\n"
    "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
    "    _log('check')\n"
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

MODULES = {
    "provenance-checker": PROVENANCE_CHECKER,
    "spec-bundle-assembler": SPEC_BUNDLE_ASSEMBLER,
    "generation-loop": GENERATION_LOOP,
    "provenance-tracker": PROVENANCE_TRACKER,
    "verifier-orchestrator": VERIFIER_ORCHESTRATOR,
    "license-scanner": LICENSE_SCANNER,
    "secret-scanner": SECRET_SCANNER,
    "provenance-writer": PROVENANCE_WRITER,
    "spec-reviewer": SPEC_REVIEWER,
}


def build_repo(repo_root, reason, notes, verify_overall):
    repo_root.mkdir(parents=True, exist_ok=True)
    log_path = repo_root.parent / (repo_root.name + "-calls.log")
    config = (
        "LOG = " + repr(str(log_path)) + "\n"
        + "REASON = " + repr(reason) + "\n"
        + "NOTES = " + repr(list(notes)) + "\n"
        + "VERIFY_OVERALL = " + repr(verify_overall) + "\n"
    )
    for slug, body in MODULES.items():
        module = slug.replace("-", "_")
        d = repo_root / "gen" / slug
        d.mkdir(parents=True, exist_ok=True)
        (d / (module + ".py")).write_text(config + PRELUDE + body)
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
        "# Foo\n"
    )
    return log_path


def read_calls(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line)["name"] for line in log_path.read_text().splitlines() if line.strip()]


def test_depends_on_changed_is_not_reverified(tmp_path):
    repo_root = tmp_path / "repo"
    log_path = build_repo(repo_root, "depends_on changed", [], "pass")

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    calls = read_calls(log_path)
    assert calls.count("run_attempts") == 1, calls
    first_run = calls.index("run_attempts")
    assert "verify" not in calls[:first_run], calls
    assert field(result, "miss_reason") == "depends_on changed"


def test_cli_prints_check_provenance_note(tmp_path, capsys):
    repo_root = tmp_path / "repo"
    note = "couldn't compare depends_on: manifest not committed"
    log_path = build_repo(repo_root, "spec_bundle_hash differs", [note], "fail")

    component_gate_runner.main(
        ["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root)]
    )

    out = capsys.readouterr().out
    assert "note: " + note in out.splitlines(), out
    calls = read_calls(log_path)
    assert "run_attempts" in calls, calls