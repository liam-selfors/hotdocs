# hotdocs-criterion: sha256:b23f6a45e29029e430fe442ca371a611397bb75662e1732110df13623a460787
import json
from pathlib import Path

import provenance_tracker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


COMPONENTS = {
    "build": ["comp-conv", "comp-other"],
    "conv": ["comp-ledger-pipe"],
    "ledger-pipe": ["comp-ledger"],
    "ledger": [],
    "other": [],
}


def write_corpus(repo_root):
    for slug, deps in COMPONENTS.items():
        d = repo_root / "specs" / "components" / slug
        d.mkdir(parents=True, exist_ok=True)
        text = (
            "---\n"
            + "id: comp-" + slug + "\n"
            + "title: " + slug + " component\n"
            + "status: draft\n"
            + "owners: [pipeline-team]\n"
            + "depends_on: [" + ", ".join(deps) + "]\n"
            + "---\n\n"
            + "# " + slug + "\n\n"
            + "A fixture component.\n"
        )
        (d / "component.md").write_text(text, encoding="utf-8")


def base_v(component_id):
    return {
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


def write_provenance_checker(repo_root, sealed_build):
    d = repo_root / "gen" / "provenance-checker"
    d.mkdir(parents=True, exist_ok=True)
    src = (
        "SEALED_BUILD = " + repr(sealed_build) + "\n"
        "\n"
        "class _Key:\n"
        "    def __init__(self, indirect_code, testing_hash):\n"
        "        self.spec_bundle_hash = 'sha256:h'\n"
        "        self.spec_bundle_parts = {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}\n"
        "        self.gate_versions = {'verifier': 'v@1'}\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "        self.indirect_code = indirect_code\n"
        "        self.testing_hash = testing_hash\n"
        "\n"
        "class _SealedKey:\n"
        "    def __init__(self, slug):\n"
        "        self.owners = ['pipeline-team']\n"
        "        self.source_path = 'pipeline/' + slug + '/'\n"
        "        self.source_hash = 'sha256:k'\n"
        "        self.verifier_version = 'verifier-orchestrator@2.0.0'\n"
        "\n"
        "def _slug(component_id):\n"
        "    return component_id[5:] if component_id.startswith('comp-') else component_id\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    if SEALED_BUILD and component_id == 'comp-build':\n"
        "        return _SealedKey('build')\n"
        "    return None\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    if component_id == 'comp-build':\n"
        "        return _Key({'ledger-pipe': 'sha256:p', 'ledger': 'sha256:new'}, 'sha256:t')\n"
        "    return _Key({}, 'sha256:e')\n"
        "\n"
        "def _v(component_id):\n"
        "    return " + repr(base_v("__ID__")).replace("'__ID__'", "component_id") + "\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    return {\n"
        "        'hit': True,\n"
        "        'reason': None,\n"
        "        'verification_report': _v(component_id),\n"
        "        'license_scan': {\n"
        "            'component_id': component_id, 'gate_version': 'ls@1', 'evaluated': False,\n"
        "            'reason': 'no-reference-corpus', 'similarity_score': None, 'block_threshold': None,\n"
        "            'blocked': False, 'matches': [], 'notified': False,\n"
        "            'notification_delivery_error': None, 'cache_hit': False,\n"
        "        },\n"
        "        'secret_scan': {\n"
        "            'scope': 'full', 'gate_version': 'ss@1', 'flagged': False, 'matches': [],\n"
        "            'allowed': [], 'digests': [], 'unused_allowlist_entries': [], 'notified': False,\n"
        "            'notification_delivery_error': None, 'cache_hit': False,\n"
        "        },\n"
        "        'environment_changes': [],\n"
        "        'environment_error': None,\n"
        "        'code_changes': [],\n"
        "        'notes': [],\n"
        "    }\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    if SEALED_BUILD and component_id == 'comp-build':\n"
        "        return {\n"
        "            'hit': True, 'sealed': True, 'reason': None,\n"
        "            'verification_report': {'overall': 'pass'},\n"
        "            'license_scan': None, 'secret_scan': None,\n"
        "            'owners': ['pipeline-team'], 'source_hash': 'sha256:k',\n"
        "            'written_at': '2026-11-02T00:00:00Z',\n"
        "        }\n"
        "    return {\n"
        "        'hit': False, 'sealed': False, 'reason': 'not_sealed',\n"
        "        'verification_report': None, 'license_scan': None, 'secret_scan': None,\n"
        "        'owners': None, 'source_hash': None, 'written_at': None,\n"
        "    }\n"
    )
    (d / "provenance_checker.py").write_text(src, encoding="utf-8")


def write_verifier(repo_root, log_path, report):
    d = repo_root / "gen" / "verifier-orchestrator"
    d.mkdir(parents=True, exist_ok=True)
    src = (
        "import copy\n"
        "import json\n"
        "\n"
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "REPORT = " + repr(report) + "\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps({'component_id': component_id, 'repo_root': str(repo_root),\n"
        "                             'judge': repr(judge), 'test_author': repr(test_author),\n"
        "                             'mutate': mutate}) + '\\n')\n"
        "    result = copy.deepcopy(REPORT)\n"
        "    result['component_id'] = component_id\n"
        "    return result\n"
    )
    (d / "verifier_orchestrator.py").write_text(src, encoding="utf-8")


def write_secret_scanner(repo_root, log_path):
    d = repo_root / "gen" / "secret-scanner"
    d.mkdir(parents=True, exist_ok=True)
    src = (
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def scan(repo_root):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(str(repo_root) + '\\n')\n"
        "    return {'flagged': False, 'matches': []}\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'ss@1'\n"
    )
    (d / "secret_scanner.py").write_text(src, encoding="utf-8")


def write_manifest(repo_root):
    d = repo_root / "gen" / "build"
    d.mkdir(parents=True, exist_ok=True)
    manifest = {
        "testing_hash": "sha256:t",
        "indirect_code": {"ledger-pipe": "sha256:p", "ledger": "sha256:old"},
    }
    (d / ".provenance.json").write_text(json.dumps(manifest), encoding="utf-8")


def setup(tmp_path, report, sealed_build=False):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    logs = tmp_path / "logs"
    logs.mkdir()
    verify_log = logs / "verify.log"
    scan_log = logs / "scan.log"
    write_corpus(repo_root)
    write_provenance_checker(repo_root, sealed_build)
    write_verifier(repo_root, verify_log, report)
    write_secret_scanner(repo_root, scan_log)
    write_manifest(repo_root)
    return repo_root, verify_log


def test_environment_failure_reason(tmp_path):
    report = base_v("comp-build")
    report["overall"] = "fail"
    report["criteria"] = [
        {
            "id": "AC-BUILD-001",
            "covers": "R-BUILD-001",
            "kind": "generated-test",
            "result": "fail",
            "failure_detail": {"message": "node not found", "expected": None, "actual": None},
            "failure_origin": "environment",
        },
        {"id": "AC-BUILD-002", "covers": "R-BUILD-002", "kind": "generated-test", "result": "pass"},
        {"id": "AC-BUILD-003", "covers": "R-BUILD-003", "kind": "compiled", "result": "pass"},
    ]
    repo_root, _ = setup(tmp_path, report)

    result = provenance_tracker.check_readiness(repo_root)

    assert list(field(result, "not_ready_reasons")) == [
        "comp-build: 1 tests fail in this environment (node not found)"
        " \u2014 fix the environment and run hotdocs verify again"
    ]


def test_interface_drift_reason(tmp_path):
    report = base_v("comp-build")
    report["overall"] = "fail"
    report["criteria"] = [
        {"id": "AC-BUILD-001", "covers": "R-BUILD-001", "kind": "generated-test", "result": "pass"},
        {"id": "AC-BUILD-002", "covers": "R-BUILD-002", "kind": "compiled", "result": "pass"},
    ]
    report["interface_drift"] = True
    report["interface_drift_findings"] = [
        "run(a) is documented, but gen/build/build.py defines run()"
    ]
    repo_root, _ = setup(tmp_path, report)

    result = provenance_tracker.check_readiness(repo_root)

    assert list(field(result, "not_ready_reasons")) == [
        "comp-build: interface drift found; ledger, reached through conv, ledger-pipe,"
        " changed its code since the record \u2014 hotdocs generate comp-build regenerates it"
    ]


def test_sealed_component_never_rerun(tmp_path):
    report = base_v("comp-build")
    repo_root, verify_log = setup(tmp_path, report, sealed_build=True)

    provenance_tracker.check_readiness(repo_root)

    assert (not verify_log.exists()) or verify_log.read_text(encoding="utf-8") == ""