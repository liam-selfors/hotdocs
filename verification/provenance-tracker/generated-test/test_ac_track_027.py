# hotdocs-criterion: sha256:99cf2a80d30c19357b3740dfc0d66f95dfeea98e5ce36a7b6d3d8f8cdb97239b
# AC-TRACK-027 (covers R-TRACK-022): a hit whose committed manifest's
# indirect_code differs from its ProvenanceKey's is run again by
# verifier-orchestrator's verify, and its not_ready_reasons entry names
# the cause; a sealed component is never run again.
import json
from pathlib import Path

import provenance_tracker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


COMPONENTS = [
    ("build", "Build", ["comp-conv", "comp-other"]),
    ("conv", "Conv", ["comp-ledger-pipe"]),
    ("ledger-pipe", "Ledger Pipe", ["comp-ledger"]),
    ("ledger", "Ledger", []),
    ("other", "Other", []),
]


def _v(component_id, **overrides):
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
    report.update(overrides)
    return report


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _build_corpus(repo_root):
    for slug, title, deps in COMPONENTS:
        text = (
            "---\n"
            "id: comp-" + slug + "\n"
            "title: " + title + "\n"
            "status: draft\n"
            "owners: [pipeline-team]\n"
            "depends_on: [" + ", ".join(deps) + "]\n"
            "sealed: true\n"
            "source_path: legacy/" + slug + "/\n"
            "---\n"
            "\n"
            "# " + title + "\n"
        )
        _write(repo_root / "specs" / "components" / slug / "component.md", text)


def _provenance_checker_source(sealed):
    return (
        "SEALED = " + repr(sealed) + "\n"
        "\n"
        "\n"
        "class _Obj:\n"
        "    def __init__(self, **kw):\n"
        "        self.__dict__.update(kw)\n"
        "\n"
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
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    if SEALED and component_id == 'comp-build':\n"
        "        return _Obj(owners=['pipeline-team'], source_path='pipeline/build/',\n"
        "                    source_hash='sha256:k',\n"
        "                    verifier_version='verifier-orchestrator@2.0.0')\n"
        "    return None\n"
        "\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    if component_id == 'comp-build':\n"
        "        indirect = {'ledger-pipe': 'sha256:p', 'ledger': 'sha256:new'}\n"
        "        testing = 'sha256:t'\n"
        "    else:\n"
        "        indirect = {}\n"
        "        testing = 'sha256:e'\n"
        "    return _Obj(\n"
        "        spec_bundle_hash='sha256:h',\n"
        "        spec_bundle_parts={'spec': 'sha256:s', 'dependency_code': 'sha256:d'},\n"
        "        gate_versions={'verifier': 'v@1'},\n"
        "        assets=[],\n"
        "        drivers=[],\n"
        "        indirect_code=indirect,\n"
        "        testing_hash=testing,\n"
        "    )\n"
        "\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root,\n"
        "                     spec_bundle_parts=None):\n"
        "    return {\n"
        "        'hit': True,\n"
        "        'reason': None,\n"
        "        'verification_report': _v(component_id),\n"
        "        'license_scan': {\n"
        "            'component_id': component_id, 'gate_version': 'ls@1',\n"
        "            'evaluated': False, 'reason': 'no-reference-corpus',\n"
        "            'similarity_score': None, 'block_threshold': None,\n"
        "            'blocked': False, 'matches': [], 'notified': False,\n"
        "            'notification_delivery_error': None, 'cache_hit': False,\n"
        "        },\n"
        "        'secret_scan': {\n"
        "            'scope': 'full', 'gate_version': 'ss@1', 'flagged': False,\n"
        "            'matches': [], 'allowed': [], 'digests': [],\n"
        "            'unused_allowlist_entries': [], 'notified': False,\n"
        "            'notification_delivery_error': None, 'cache_hit': False,\n"
        "        },\n"
        "        'environment_changes': [],\n"
        "        'environment_error': None,\n"
        "        'code_changes': [],\n"
        "        'notes': [],\n"
        "    }\n"
        "\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    return {\n"
        "        'hit': True,\n"
        "        'sealed': True,\n"
        "        'reason': None,\n"
        "        'verification_report': {'overall': 'pass'},\n"
        "        'license_scan': None,\n"
        "        'secret_scan': None,\n"
        "        'owners': ['pipeline-team'],\n"
        "        'source_hash': 'sha256:k',\n"
        "        'written_at': '2026-11-02T00:00:00Z',\n"
        "    }\n"
    )


def _verifier_source(log_path, report):
    return (
        "import copy\n"
        "import json\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "REPORT = " + repr(report) + "\n"
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps({'args': [component_id, str(repo_root)],\n"
        "                            'kwargs': {'judge': repr(judge),\n"
        "                                       'test_author': repr(test_author),\n"
        "                                       'mutate': mutate}}) + '\\n')\n"
        "    result = copy.deepcopy(REPORT)\n"
        "    result['component_id'] = component_id\n"
        "    return result\n"
    )


def _secret_scanner_source(log_path):
    return (
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def scan(repo_root):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(str(repo_root) + '\\n')\n"
        "    return {'flagged': False, 'matches': []}\n"
    )


def _setup(tmp_path, report, sealed=False):
    repo_root = tmp_path / "repo"
    logs = tmp_path / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    verify_log = logs / "verify.log"
    scan_log = logs / "scan.log"
    _build_corpus(repo_root)
    _write(
        repo_root / "gen" / "provenance-checker" / "provenance_checker.py",
        _provenance_checker_source(sealed),
    )
    _write(
        repo_root / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py",
        _verifier_source(verify_log, report),
    )
    _write(
        repo_root / "gen" / "secret-scanner" / "secret_scanner.py",
        _secret_scanner_source(scan_log),
    )
    manifest = {
        "testing_hash": "sha256:t",
        "indirect_code": {"ledger-pipe": "sha256:p", "ledger": "sha256:old"},
    }
    _write(repo_root / "gen" / "build" / ".provenance.json", json.dumps(manifest))
    return repo_root, verify_log


def test_environment_failure_reason(tmp_path):
    report = _v(
        "comp-build",
        overall="fail",
        criteria=[
            {"id": "AC-BUILD-001", "covers": "R-BUILD-001",
             "kind": "generated-test", "result": "pass"},
            {"id": "AC-BUILD-002", "covers": "R-BUILD-002",
             "kind": "generated-test", "result": "fail",
             "failure_detail": {"message": "node not found",
                                "expected": None, "actual": None},
             "failure_origin": "environment"},
            {"id": "AC-BUILD-003", "covers": "R-BUILD-003",
             "kind": "compiled", "result": "pass"},
        ],
        requirement_results={"R-BUILD-001": "pass", "R-BUILD-002": "fail",
                             "R-BUILD-003": "pass"},
    )
    repo_root, _ = _setup(tmp_path, report)
    result = provenance_tracker.check_readiness(repo_root)
    assert list(field(result, "not_ready_reasons")) == [
        "comp-build: 1 tests fail in this environment (node not found) "
        "\u2014 fix the environment and run hotdocs verify again"
    ]


def test_interface_drift_reason(tmp_path):
    report = _v(
        "comp-build",
        overall="fail",
        criteria=[
            {"id": "AC-BUILD-001", "covers": "R-BUILD-001",
             "kind": "generated-test", "result": "pass"},
            {"id": "AC-BUILD-002", "covers": "R-BUILD-002",
             "kind": "compiled", "result": "pass"},
        ],
        requirement_results={"R-BUILD-001": "pass", "R-BUILD-002": "pass"},
        interface_drift=True,
        interface_drift_findings=[
            "run(a) is documented, but gen/build/build.py defines run()"
        ],
    )
    repo_root, _ = _setup(tmp_path, report)
    result = provenance_tracker.check_readiness(repo_root)
    assert list(field(result, "not_ready_reasons")) == [
        "comp-build: interface drift found; ledger, reached through conv, "
        "ledger-pipe, changed its code since the record \u2014 hotdocs "
        "generate comp-build regenerates it"
    ]


def test_sealed_component_never_run_again(tmp_path):
    report = _v("comp-build")
    repo_root, verify_log = _setup(tmp_path, report, sealed=True)
    provenance_tracker.check_readiness(repo_root)
    assert (not verify_log.exists()) or verify_log.read_text(encoding="utf-8") == ""