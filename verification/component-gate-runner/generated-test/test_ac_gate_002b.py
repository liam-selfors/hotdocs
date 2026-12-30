# hotdocs-criterion: sha256:2bf945394d6e7df7a6d2d9606546451da99185f540d59750324ca8f2a1e33535
import json
import sys
import uuid
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


LOG_HELPER = (
    "import json\n"
    "import sys\n"
    "\n"
    "def _log(name, **kw):\n"
    "    entry = {'call': name}\n"
    "    entry.update(kw)\n"
    "    with open(LOG, 'a') as f:\n"
    "        f.write(json.dumps(entry) + '\\n')\n"
    "\n"
)

V_SRC = (
    "def _v(component_id):\n"
    "    return {\n"
    "        'component_id': component_id, 'criteria': [], 'requirement_results': {},\n"
    "        'interface_drift': False, 'interface_drift_findings': [],\n"
    "        'mutation_score': 1.0, 'mutation_error': None, 'mutation_threshold': 0.8,\n"
    "        'mutation_mutants': 10, 'mutation_killed': 10, 'mutation_survivors': [],\n"
    "        'assets': [], 'drivers': [], 'containment': 'contained by the caller',\n"
    "        'overall': 'pass',\n"
    "    }\n"
    "\n"
)

PROVENANCE_CHECKER = (
    "class _SealedKey:\n"
    "    def __init__(self):\n"
    "        self.owners = ['pipeline-team']\n"
    "        self.source_path = 'pipeline/foo/'\n"
    "        self.source_hash = 'sha256:k'\n"
    "        self.verifier_version = 'verifier-orchestrator@2.0.0'\n"
    "\n"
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
    "    return _SealedKey()\n"
    "\n"
    "def current_provenance_key(component_id, repo_root):\n"
    "    _log('current_provenance_key', component_id=component_id)\n"
    "    return _Key()\n"
    "\n"
    "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
    "    _log('check_provenance', component_id=component_id)\n"
    "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
    "            'license_scan': None, 'secret_scan': None, 'environment_changes': [],\n"
    "            'environment_error': None, 'code_changes': [], 'notes': []}\n"
    "\n"
    "def check_sealed_provenance(component_id, repo_root):\n"
    "    _log('check_sealed_provenance', component_id=component_id)\n"
    "    return {'hit': True, 'sealed': True, 'reason': None,\n"
    "            'verification_report': {'overall': 'pass'}, 'license_scan': None,\n"
    "            'secret_scan': None, 'owners': ['pipeline-team'],\n"
    "            'source_hash': 'sha256:k', 'written_at': '2026-01-01T00:00:00Z'}\n"
)

GENERATION_LOOP = (
    "def make_closures(model, seed, repo_root, llm_backend=None):\n"
    "    _log('make_closures', model=model, seed=seed, repo_root=str(repo_root),\n"
    "         repo_root_is_path=hasattr(repo_root, 'joinpath'),\n"
    "         llm_backend_is_none=llm_backend is None)\n"
    "    s = sys.modules[SENT]\n"
    "    return (s.test_author, s.judge)\n"
    "\n"
    "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
    "                 retry_feedback=None, seed=0, llm_backend=None,\n"
    "                 allow_unisolated_exec=False, on_attempt=None):\n"
    "    _log('run_attempts', component_id=component_id)\n"
    "    raise RuntimeError('run_attempts must not be called for a sealed component')\n"
    "\n"
    "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
    "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
    "                      'missing_asset', 'malformed_layout')\n"
)

VERIFIER = (
    "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
    "DEFAULT_TEST_TIMEOUT = 300.0\n"
    "\n"
    "def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):\n"
    "    s = sys.modules[SENT]\n"
    "    _log('verify', component_id=component_id, repo_root=str(repo_root),\n"
    "         judge_is_sentinel_judge=judge is s.judge,\n"
    "         test_author_is_sentinel_test_author=test_author is s.test_author,\n"
    "         judge_is_none=judge is None, test_author_is_none=test_author is None,\n"
    "         mutate=mutate)\n"
    "    return _v(component_id)\n"
)

LICENSE = (
    "def scan(component_id, repo_root):\n"
    "    _log('license_scan', component_id=component_id)\n"
    "    return {'component_id': component_id, 'gate_version': 'ls@1', 'evaluated': False,\n"
    "            'reason': 'no-reference-corpus', 'similarity_score': None,\n"
    "            'block_threshold': None, 'blocked': False, 'matches': [],\n"
    "            'notified': False, 'notification_delivery_error': None, 'cache_hit': False}\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return 'ls@1'\n"
)

SECRET = (
    "def scan(repo_root):\n"
    "    _log('secret_scan')\n"
    "    return {'scope': 'full', 'gate_version': 'ss@1', 'flagged': False, 'matches': [],\n"
    "            'allowed': [], 'digests': [], 'unused_allowlist_entries': [],\n"
    "            'notified': False, 'notification_delivery_error': None, 'cache_hit': False}\n"
    "\n"
    "def scan_files(paths, repo_root=None):\n"
    "    return scan(repo_root)\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return 'ss@1'\n"
)

WRITER = (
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

ASSEMBLER = (
    "class PreconditionFailure(Exception):\n"
    "    pass\n"
    "\n"
    "def assemble(component_id, repo_root, mode='cold'):\n"
    "    _log('assemble', component_id=component_id)\n"
    "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:h'}\n"
    "\n"
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    _log('assemble_criterion', component_id=component_id)\n"
    "    return {}\n"
    "\n"
    "def criterion_headers(component_id, repo_root):\n"
    "    _log('criterion_headers', component_id=component_id)\n"
    "    return {}\n"
)

TRACKER = (
    "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
    "    _log('write_attempt_record', component_id=component_id)\n"
    "    return {}\n"
)

REVIEWER = (
    "def open_contradictions(component_id, repo_root):\n"
    "    _log('open_contradictions', component_id=component_id)\n"
    "    return []\n"
)


def _write_fake(repo_root, slug, body, log_path, sent_name, extra=""):
    module = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    src = (
        "LOG = " + repr(str(log_path)) + "\n"
        + "SENT = " + repr(sent_name) + "\n"
        + LOG_HELPER
        + extra
        + body
    )
    (d / (module + ".py")).write_text(src)


def _read_log(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text().splitlines() if line.strip()]


def test_ac_gate_002b_sealed_closures_from_make_closures(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"

    sent_name = "ac_gate_002b_sentinels_" + uuid.uuid4().hex
    sentinels = type(sys)(sent_name)

    def sentinel_test_author(bundle):
        return {"model_call_error": None, "file": None}

    def sentinel_judge(bundle):
        return {"result": "pass", "rationale": None}

    sentinels.test_author = sentinel_test_author
    sentinels.judge = sentinel_judge
    sys.modules[sent_name] = sentinels

    try:
        _write_fake(repo_root, "provenance-checker", PROVENANCE_CHECKER, log_path, sent_name)
        _write_fake(repo_root, "generation-loop", GENERATION_LOOP, log_path, sent_name)
        _write_fake(repo_root, "verifier-orchestrator", VERIFIER, log_path, sent_name, extra=V_SRC)
        _write_fake(repo_root, "license-scanner", LICENSE, log_path, sent_name)
        _write_fake(repo_root, "secret-scanner", SECRET, log_path, sent_name)
        _write_fake(repo_root, "provenance-writer", WRITER, log_path, sent_name)
        _write_fake(repo_root, "spec-bundle-assembler", ASSEMBLER, log_path, sent_name)
        _write_fake(repo_root, "provenance-tracker", TRACKER, log_path, sent_name)
        _write_fake(repo_root, "spec-reviewer", REVIEWER, log_path, sent_name)

        result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m", seed=5)
        assert result is not None

        calls = _read_log(log_path)
        names = [c["call"] for c in calls]

        mc = [c for c in calls if c["call"] == "make_closures"]
        assert len(mc) == 1, names
        assert mc[0]["model"] == "m"
        assert mc[0]["seed"] == 5
        assert mc[0]["repo_root"] == str(repo_root)
        assert mc[0]["repo_root_is_path"] is True

        vc = [c for c in calls if c["call"] == "verify"]
        assert len(vc) == 1, names
        assert vc[0]["judge_is_sentinel_judge"] is True
        assert vc[0]["test_author_is_sentinel_test_author"] is True
        assert names.index("make_closures") < names.index("verify")
        assert "run_attempts" not in names
    finally:
        sys.modules.pop(sent_name, None)