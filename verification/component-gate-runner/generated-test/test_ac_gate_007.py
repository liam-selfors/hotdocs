# hotdocs-criterion: sha256:75cb28f841e02f6a5f6b60e32ef0c033810648b7d865d813e93026691b6b052a
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _report(overall):
    return {
        "component_id": "comp-foo",
        "criteria": [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled",
             "result": "pass" if overall == "pass" else "fail"},
            {"id": "AC-FOO-002", "covers": "R-FOO-002", "kind": "generated-test",
             "result": "pass"},
        ],
        "requirement_results": {
            "R-FOO-001": "pass" if overall == "pass" else "fail",
            "R-FOO-002": "pass",
        },
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": None,
        "mutation_error": None,
        "mutation_threshold": None,
        "mutation_mutants": None,
        "mutation_killed": None,
        "mutation_survivors": [],
        "assets": [],
        "drivers": [],
        "overall": overall,
    }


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

LOG_HELPER = (
    "import json\n"
    "def _log(name, args):\n"
    "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(json.dumps({'name': name, 'args': args}, default=repr, sort_keys=True) + '\\n')\n"
    "def _field(value, name):\n"
    "    return value[name] if isinstance(value, dict) else getattr(value, name)\n"
)

PROVENANCE_CHECKER = """
class _Obj:
    def __init__(self, **kw):
        self.__dict__.update(kw)

def current_sealed_key(component_id, repo_root):
    _log('current_sealed_key', {'component_id': component_id, 'repo_root': str(repo_root)})
    if SEALED and component_id == 'comp-foo':
        return _Obj(owners=['pipeline-team'], source_path='pipeline/foo/',
                    source_hash='sha256:k', verifier_version='verifier-orchestrator@2.0.0')
    return None

def current_provenance_key(component_id, repo_root):
    _log('current_provenance_key', {'component_id': component_id})
    return _Obj(
        spec_bundle_hash='sha256:abc',
        spec_bundle_parts={'spec': 'sha256:s', 'dependency_code': 'sha256:d'},
        gate_versions={
            'compiler': 'criterion-compiler@1.0.0',
            'generated_test': 'generated_test@1.0.0',
            'verifier': 'verifier-orchestrator@2.0.0',
            'license_scanner': 'license_scanner@4.0.0-no-reference-corpus',
            'secret_scanner': 'secret_scanner@0.0.0',
            'generator': 'generator@3.0.0+v11',
        },
        assets=[{'kind': 'python', 'path': '.', 'definition_sha256': None,
                 'adapter_sha256': 'sha256:a', 'versions': {'python': '3.12.4'},
                 'lockfile_sha256': None}],
        drivers=[],
    )

def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):
    _log('check_provenance', {'component_id': component_id})
    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,
            'license_scan': None, 'secret_scan': None, 'environment_changes': [],
            'environment_error': None, 'code_changes': []}

def check_sealed_provenance(component_id, repo_root):
    _log('check_sealed_provenance', {'component_id': component_id})
    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,
            'license_scan': None, 'secret_scan': None, 'owners': None,
            'source_hash': None, 'written_at': None}
"""

SPEC_BUNDLE_ASSEMBLER = """
class PreconditionFailure(Exception):
    pass

def assemble(component_id, repo_root, mode='cold'):
    _log('assemble', {'component_id': component_id, 'mode': mode})
    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:abc', 'spec': '',
            'interface': '', 'constraints': '', 'dependency_interfaces': {},
            'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',
            'hint_code': None,
            'spec_bundle_parts': {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}}

def assemble_criterion(component_id, criterion_id, repo_root):
    _log('assemble_criterion', {'component_id': component_id})
    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',
            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',
            'dependency_interfaces': {}, 'testing': ''}
"""

GENERATION_LOOP = """
RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',
                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',
                      'missing_asset', 'malformed_layout')

def make_closures(model, seed, repo_root, llm_backend=None):
    _log('make_closures', {'model': model, 'seed': seed})
    def test_author(bundle):
        return {'model_call_error': None, 'file': None}
    def judge(bundle):
        return {'result': 'pass', 'rationale': None}
    return (test_author, judge)

def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,
                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,
                 on_attempt=None):
    _log('run_attempts', {'component_id': component_id})
    gen = {'component_id': component_id, 'spec_bundle_hash': 'sha256:abc', 'model': model,
           'prompt_version': 'v12', 'cache_hit': False, 'files': {'foo.py': 'X = 1'},
           'model_call_error': None, 'refused': None, 'retry_feedback': None,
           'mode': 'single', 'transcript_sha256': None, 'turns': 1, 'tool_calls': 0,
           'isolation': None}
    report = REPORT
    attempt = {'number': 1, 'outcome': 'passed', 'retry_feedback': [], 'error_category': None,
               'surface_ok': True, 'overall': 'pass', 'failed_requirements': [],
               'transcript_sha256': None, 'reauthored_tests': []}
    if on_attempt is not None:
        on_attempt(attempt, gen, report)
    return {'passed': True, 'stop_reason': 'passed', 'attempts': [attempt],
            'generation_result': gen, 'verification_report': report,
            'surface_report': {'ok': True, 'findings': []}}
"""

PROVENANCE_TRACKER = """
def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):
    _log('write_attempt_record', {'component_id': component_id, 'spec_bundle_hash': spec_bundle_hash})
    return {'attempt_id': '2026-01-01T00:00:00Z-a1b2c3', 'component_id': component_id,
            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,
            'generation': {}, 'verification': None}

def last_requirement_failures(component_id, repo_root):
    return []

def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,
                    rerun_on_env_drift=False, rerun=None):
    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},
            'secret_scan': None, 'not_ready_reasons': []}
"""

VERIFIER = """
GATE_VERSION = 'verifier-orchestrator@2.0.0'
DEFAULT_TEST_TIMEOUT = 300.0

def verify(component_id, repo_root, judge=None, test_author=None):
    _log('verify', {'component_id': component_id})
    return REPORT
"""

LICENSE = """
def scan(component_id, repo_root):
    _log('license_scanner.scan', {'component_id': component_id})
    return dict(RESULT)

def gate_version(repo_root):
    return RESULT['gate_version']
"""

SECRET = """
def scan(repo_root):
    _log('secret_scanner.scan', {'repo_root': str(repo_root)})
    return dict(RESULT)

def scan_files(paths, repo_root=None):
    return dict(RESULT)

def gate_version(repo_root):
    return RESULT['gate_version']

class AllowlistInvalidError(Exception):
    pass

def propose(repo_root):
    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}
"""

PROVENANCE_WRITER = """
class InvalidSealedInputError(Exception):
    pass

class MissingInputError(Exception):
    pass

def write_provenance(component_id, inputs, repo_root):
    _log('write_provenance', {'component_id': component_id})
    return None

def write_sealed_provenance(component_id, inputs, repo_root):
    _log('write_sealed_provenance', {
        'component_id': component_id,
        'inputs': {
            'component_id': _field(inputs, 'component_id'),
            'owners': list(_field(inputs, 'owners')),
            'source_path': _field(inputs, 'source_path'),
            'source_hash': _field(inputs, 'source_hash'),
            'verifier_version': _field(inputs, 'verifier_version'),
            'verification_report': _field(inputs, 'verification_report'),
        },
    })
    return None

def code_files(component_id, repo_root):
    return {}
"""

SPEC_REVIEWER = """
def open_contradictions(component_id, repo_root):
    _log('open_contradictions', {'component_id': component_id})
    return []

def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):
    return {'targets': list(targets), 'criteria_checked': [], 'findings': [], 'gaps': [],
            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}

def glossary_judge(model, llm_backend=None):
    def judge(term, local_text, glossary_text):
        return None
    return judge

def main(argv=None):
    return 0
"""


def _write(repo_root, slug, source):
    module = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(source, encoding="utf-8")


def _setup(repo_root, log, sealed, overall):
    header = "LOG = " + repr(str(log)) + "\n" + LOG_HELPER
    report = _report(overall)
    _write(repo_root, "provenance-checker",
           header + "SEALED = " + repr(sealed) + "\n" + PROVENANCE_CHECKER)
    _write(repo_root, "spec-bundle-assembler", header + SPEC_BUNDLE_ASSEMBLER)
    _write(repo_root, "generation-loop",
           header + "REPORT = " + repr(_report("pass")) + "\n" + GENERATION_LOOP)
    _write(repo_root, "provenance-tracker", header + PROVENANCE_TRACKER)
    _write(repo_root, "verifier-orchestrator",
           header + "REPORT = " + repr(report) + "\n" + VERIFIER)
    _write(repo_root, "license-scanner",
           header + "RESULT = " + repr(LICENSE_RESULT) + "\n" + LICENSE)
    _write(repo_root, "secret-scanner",
           header + "RESULT = " + repr(SECRET_RESULT) + "\n" + SECRET)
    _write(repo_root, "provenance-writer", header + PROVENANCE_WRITER)
    _write(repo_root, "spec-reviewer", header + SPEC_REVIEWER)
    return report


def _read_log(log):
    if not log.exists():
        return []
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines() if line.strip()]


def _names(entries):
    return [e["name"] for e in entries]


NEVER_SEALED = [
    "check_provenance", "current_provenance_key", "assemble", "run_attempts",
    "write_attempt_record", "write_provenance",
]


def test_sealed_component_pass_reverifies_and_writes_sealed_provenance(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    report = _setup(repo_root, log, sealed=True, overall="pass")

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    entries = _read_log(log)
    names = _names(entries)
    for name in NEVER_SEALED:
        assert name not in names, name + " was called for a sealed component"
    assert names.count("verify") == 1
    assert names.count("license_scanner.scan") == 1
    assert names.count("secret_scanner.scan") == 1
    assert names.count("write_sealed_provenance") == 1

    w = names.index("write_sealed_provenance")
    assert names.index("verify") < w
    assert names.index("license_scanner.scan") < w
    assert names.index("secret_scanner.scan") < w

    args = entries[w]["args"]
    assert args["component_id"] == "comp-foo"
    inputs = args["inputs"]
    assert inputs["component_id"] == "comp-foo"
    assert inputs["owners"] == ["pipeline-team"]
    assert inputs["source_path"] == "pipeline/foo/"
    assert inputs["source_hash"] == "sha256:k"
    assert inputs["verifier_version"] == "verifier-orchestrator@2.0.0"
    assert inputs["verification_report"] == report

    assert field(result, "provenance_hit") is False
    assert field(result, "blocked") is False


def test_sealed_component_fail_blocks_and_still_writes_sealed_provenance(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    report = _setup(repo_root, log, sealed=True, overall="fail")

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    assert field(result, "blocked") is True
    assert field(result, "block_reason") == "verification_failed"

    entries = _read_log(log)
    names = _names(entries)
    assert names.count("write_sealed_provenance") == 1
    w = names.index("write_sealed_provenance")
    inputs = entries[w]["args"]["inputs"]
    assert inputs["verification_report"] == report
    assert inputs["verification_report"]["overall"] == "fail"


def test_non_sealed_component_never_writes_sealed_provenance(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    _setup(repo_root, log, sealed=False, overall="pass")

    component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    names = _names(_read_log(log))
    assert "write_sealed_provenance" not in names
    assert "make_closures" not in names

    expected = [
        "current_provenance_key", "check_provenance", "assemble", "run_attempts",
        "write_attempt_record", "license_scanner.scan", "secret_scanner.scan",
        "write_provenance",
    ]
    relevant = [n for n in names if n in expected]
    assert relevant == expected