# hotdocs-criterion: sha256:75d46e5afdd64d61a0b560849379a7761bc730f2c42f9454ecea9f587ada009c
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _header(log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "def _log(name, **kw):\n"
        "    entry = dict(kw)\n"
        "    entry['call'] = name\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps(entry, default=repr, sort_keys=True) + '\\n')\n"
        "\n"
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
        "def _l(component_id):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'gate_version': 'ls@1',\n"
        "        'evaluated': False,\n"
        "        'reason': 'no-reference-corpus',\n"
        "        'similarity_score': None,\n"
        "        'block_threshold': None,\n"
        "        'blocked': False,\n"
        "        'matches': [],\n"
        "        'notified': False,\n"
        "        'notification_delivery_error': None,\n"
        "        'cache_hit': False,\n"
        "    }\n"
        "\n"
        "def _s():\n"
        "    return {\n"
        "        'scope': 'full',\n"
        "        'gate_version': 'ss@1',\n"
        "        'flagged': False,\n"
        "        'matches': [],\n"
        "        'allowed': [],\n"
        "        'digests': [],\n"
        "        'unused_allowlist_entries': [],\n"
        "        'notified': False,\n"
        "        'notification_delivery_error': None,\n"
        "        'cache_hit': False,\n"
        "    }\n"
        "\n"
    )


def _write_module(repo_root, slug, log_path, body):
    module = slug.replace("-", "_")
    d = Path(repo_root) / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(_header(log_path) + body, encoding="utf-8")


PROVENANCE_CHECKER = (
    "class _Key:\n"
    "    def __init__(self):\n"
    "        self.spec_bundle_hash = 'sha256:h'\n"
    "        self.spec_bundle_parts = {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}\n"
    "        self.gate_versions = {'verifier': 'v@1'}\n"
    "        self.assets = []\n"
    "        self.drivers = []\n"
    "        self.indirect_code = {}\n"
    "        self.testing_hash = 'sha256:e'\n"
    "\n"
    "def current_sealed_key(component_id, repo_root):\n"
    "    _log('current_sealed_key', component_id=component_id, repo_root=str(repo_root))\n"
    "    return None\n"
    "\n"
    "def current_provenance_key(component_id, repo_root):\n"
    "    _log('current_provenance_key', component_id=component_id, repo_root=str(repo_root))\n"
    "    return _Key()\n"
    "\n"
    "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
    "    _log('check_provenance', component_id=component_id, repo_root=str(repo_root))\n"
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
    "    _log('check_sealed_provenance', component_id=component_id, repo_root=str(repo_root))\n"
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
    "    bundle = {\n"
    "        'component_id': component_id,\n"
    "        'spec_bundle_hash': 'sha256:h',\n"
    "        'spec': 'assembled spec text',\n"
    "        'interface': 'assembled interface text',\n"
    "        'constraints': '',\n"
    "        'dependency_interfaces': {},\n"
    "        'dependency_context': {},\n"
    "        'dependency_usage': {},\n"
    "        'vars': {},\n"
    "        'glossary': '',\n"
    "        'hint_code': None,\n"
    "        'spec_bundle_parts': {'spec': 'sha256:s', 'dependency_code': 'sha256:d'},\n"
    "        'indirect_code': {},\n"
    "        'testing_hash': 'sha256:e',\n"
    "    }\n"
    "    _log('assemble', component_id=component_id, repo_root=str(repo_root),\n"
    "         repo_root_type=type(repo_root).__name__, mode=mode,\n"
    "         bundle_id=id(bundle), bundle=bundle)\n"
    "    return bundle\n"
    "\n"
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    _log('assemble_criterion', component_id=component_id, criterion_id=criterion_id)\n"
    "    return {\n"
    "        'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',\n"
    "        'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
    "        'dependency_interfaces': {}, 'testing': '', 'fixtures': {},\n"
    "    }\n"
    "\n"
    "def criterion_headers(component_id, repo_root):\n"
    "    _log('criterion_headers', component_id=component_id, repo_root=str(repo_root))\n"
    "    return {}\n"
)

GENERATION_LOOP = (
    "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
    "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
    "                      'missing_asset', 'malformed_layout')\n"
    "\n"
    "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
    "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
    "                 on_attempt=None):\n"
    "    try:\n"
    "        bundle_json = json.loads(json.dumps(bundle, default=repr, sort_keys=True))\n"
    "    except Exception:\n"
    "        bundle_json = repr(bundle)\n"
    "    _log('run_attempts', component_id=component_id, bundle_id=id(bundle), bundle=bundle_json,\n"
    "         repo_root=str(repo_root), repo_root_type=type(repo_root).__name__, model=model,\n"
    "         mode=mode, max_attempts=max_attempts, retry_feedback=retry_feedback, seed=seed,\n"
    "         llm_backend_id=id(llm_backend), allow_unisolated_exec=allow_unisolated_exec,\n"
    "         on_attempt_callable=callable(on_attempt))\n"
    "    return {\n"
    "        'passed': True,\n"
    "        'stop_reason': 'passed',\n"
    "        'attempts': [{\n"
    "            'number': 1, 'outcome': 'passed', 'retry_feedback': [],\n"
    "            'error_category': None, 'surface_ok': True, 'overall': 'pass',\n"
    "            'failed_requirements': [], 'transcript_sha256': None, 'reauthored_tests': [],\n"
    "        }],\n"
    "        'generation_result': {\n"
    "            'component_id': component_id, 'spec_bundle_hash': 'sha256:h', 'model': 'm',\n"
    "            'prompt_version': 'v1', 'cache_hit': False, 'files': {'foo.py': 'x = 1\\n'},\n"
    "            'model_call_error': None, 'refused': None, 'retry_feedback': None,\n"
    "            'mode': 'single', 'transcript_sha256': None, 'turns': 1, 'tool_calls': 0,\n"
    "            'isolation': None,\n"
    "        },\n"
    "        'verification_report': _v(component_id),\n"
    "        'surface_report': {'ok': True, 'findings': []},\n"
    "    }\n"
    "\n"
    "def make_closures(model, seed, repo_root, llm_backend=None):\n"
    "    _log('make_closures', model=model, seed=seed, repo_root=str(repo_root))\n"
    "    def test_author(bundle):\n"
    "        return {'model_call_error': None, 'file': None}\n"
    "    def judge(bundle):\n"
    "        return {'result': 'pass', 'rationale': None}\n"
    "    return (test_author, judge)\n"
)

PROVENANCE_TRACKER = (
    "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
    "    _log('write_attempt_record', component_id=component_id)\n"
    "    return {\n"
    "        'attempt_id': '2026-01-01T00:00:00Z-aaaaaa', 'component_id': component_id,\n"
    "        'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
    "        'generation': {}, 'verification': None,\n"
    "    }\n"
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
)

VERIFIER_ORCHESTRATOR = (
    "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
    "DEFAULT_TEST_TIMEOUT = 300.0\n"
    "\n"
    "def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):\n"
    "    _log('verify', component_id=component_id, repo_root=str(repo_root), mutate=mutate)\n"
    "    return _v(component_id)\n"
)

LICENSE_SCANNER = (
    "def scan(component_id, repo_root):\n"
    "    _log('license_scan', component_id=component_id, repo_root=str(repo_root))\n"
    "    return _l(component_id)\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return 'ls@1'\n"
)

SECRET_SCANNER = (
    "class AllowlistInvalidError(Exception):\n"
    "    pass\n"
    "\n"
    "def scan(repo_root):\n"
    "    _log('secret_scan', repo_root=str(repo_root))\n"
    "    return _s()\n"
    "\n"
    "def scan_files(paths, repo_root=None):\n"
    "    _log('secret_scan_files')\n"
    "    result = _s()\n"
    "    result['scope'] = 'precommit'\n"
    "    return result\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return 'ss@1'\n"
    "\n"
    "def propose(repo_root):\n"
    "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
)

PROVENANCE_WRITER = (
    "class InvalidSealedInputError(Exception):\n"
    "    pass\n"
    "\n"
    "class MissingInputError(Exception):\n"
    "    pass\n"
    "\n"
    "def write_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_provenance', component_id=component_id)\n"
    "    return None\n"
    "\n"
    "def write_sealed_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_sealed_provenance', component_id=component_id)\n"
    "    return None\n"
    "\n"
    "def code_files(component_id, repo_root):\n"
    "    return {}\n"
)

SPEC_REVIEWER = (
    "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
    "    _log('spec_check')\n"
    "    return {'targets': list(targets), 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
    "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
    "\n"
    "def glossary_judge(model, llm_backend=None):\n"
    "    def judge(term, local_text, glossary_text):\n"
    "        return None\n"
    "    return judge\n"
    "\n"
    "def open_contradictions(component_id, repo_root):\n"
    "    _log('open_contradictions', component_id=component_id, repo_root=str(repo_root))\n"
    "    return []\n"
    "\n"
    "def main(argv=None):\n"
    "    return 0\n"
)


class _SentinelBackend:
    def __call__(self, prompt, model, **params):
        return {"text": "", "model": model, "backend": "mock", "model_call_error": None}


def _setup(repo_root, log_path):
    _write_module(repo_root, "provenance-checker", log_path, PROVENANCE_CHECKER)
    _write_module(repo_root, "spec-bundle-assembler", log_path, SPEC_BUNDLE_ASSEMBLER)
    _write_module(repo_root, "generation-loop", log_path, GENERATION_LOOP)
    _write_module(repo_root, "provenance-tracker", log_path, PROVENANCE_TRACKER)
    _write_module(repo_root, "verifier-orchestrator", log_path, VERIFIER_ORCHESTRATOR)
    _write_module(repo_root, "license-scanner", log_path, LICENSE_SCANNER)
    _write_module(repo_root, "secret-scanner", log_path, SECRET_SCANNER)
    _write_module(repo_root, "provenance-writer", log_path, PROVENANCE_WRITER)
    _write_module(repo_root, "spec-reviewer", log_path, SPEC_REVIEWER)
    comp_dir = Path(repo_root) / "specs" / "components" / "foo"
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


def _read_log(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_ac_gate_002a_miss_assembles_cold_then_runs_attempts_with_own_args(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _setup(repo_root, log_path)

    backend = _SentinelBackend()

    component_gate_runner.run_component_gates(
        "comp-foo",
        repo_root,
        "m",
        seed=3,
        llm_backend=backend,
        retry_feedback=["R-FOO-002"],
        max_attempts=2,
        mode="agentic",
        allow_unisolated_exec=True,
    )

    entries = _read_log(log_path)
    calls = [e["call"] for e in entries]

    assert calls.count("assemble") == 1, calls
    assert calls.count("run_attempts") == 1, calls
    assert calls.index("assemble") < calls.index("run_attempts"), calls

    assemble_entry = entries[calls.index("assemble")]
    run_entry = entries[calls.index("run_attempts")]

    # assemble received mode "cold"
    assert assemble_entry["mode"] == "cold"
    assert assemble_entry["component_id"] == "comp-foo"

    # run_attempts received the expected arguments
    assert run_entry["component_id"] == "comp-foo"
    assert run_entry["bundle_id"] == assemble_entry["bundle_id"]
    assert run_entry["bundle"] == assemble_entry["bundle"]
    assert run_entry["repo_root"] == str(repo_root)
    assert run_entry["repo_root_type"] == type(repo_root).__name__
    assert run_entry["model"] == "m"
    assert run_entry["mode"] == "agentic"
    assert run_entry["max_attempts"] == 2
    assert run_entry["retry_feedback"] == ["R-FOO-002"]
    assert run_entry["seed"] == 3
    assert run_entry["llm_backend_id"] == id(backend)
    assert run_entry["allow_unisolated_exec"] is True
    assert run_entry["on_attempt_callable"] is True