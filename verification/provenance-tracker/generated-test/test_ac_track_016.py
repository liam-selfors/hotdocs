# hotdocs-criterion: sha256:1bae8dd64f6d87a4bcfc0f0f0e2a40ccfd7a186f6b09b70c74ab2f0b37a68d32
"""AC-TRACK-016: check_readiness judges secrets by one fresh repository scan
(secret-scanner's scan(repo_root)), never by a component's stored secret_scan.
"""

import copy
from pathlib import Path

import pytest

import provenance_tracker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


STORED_SECRET_SCAN = {
    "scope": "full",
    "gate_version": "secret_scanner@0.0.0",
    "flagged": True,
    "matches": [],
    "allowed": [],
    "digests": [],
    "unused_allowlist_entries": [],
    "notified": False,
    "notification_delivery_error": None,
    "cache_hit": False,
}

VERIFICATION_REPORT = {
    "component_id": "comp-plain",
    "criteria": [
        {"id": "AC-PLAIN-001", "covers": "R-PLAIN-001", "kind": "compiled", "result": "pass"},
    ],
    "requirement_results": {"R-PLAIN-001": "pass"},
    "interface_drift": False,
    "mutation_score": 0.9,
    "mutation_error": None,
    "mutation_threshold": 0.8,
    "mutation_mutants": 10,
    "mutation_killed": 9,
    "mutation_survivors": ["plain.py:1: a < b -> a >= b"],
    "assets": [
        {
            "kind": "python",
            "path": ".",
            "definition_sha256": None,
            "adapter_sha256": "sha256:" + "0" * 64,
            "versions": {"python": "3.12.4"},
            "lockfile_sha256": None,
        }
    ],
    "drivers": [],
    "overall": "pass",
}

LICENSE_SCAN = {
    "component_id": "comp-plain",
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

GATE_VERSIONS = {
    "compiler": "criterion-compiler@1.0.0",
    "generated_test": "generated_test@1.0.0",
    "verifier": "verifier-orchestrator@5.0.0",
    "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
    "secret_scanner": "secret_scanner@0.0.0",
    "generator": "generator@3.0.0+v11",
}

PROVENANCE_KEY = {
    "spec_bundle_hash": "sha256:" + "a" * 64,
    "spec_bundle_parts": {"spec": "sha256:" + "b" * 64, "dependency_code": "sha256:" + "c" * 64},
    "gate_versions": GATE_VERSIONS,
    "assets": [
        {
            "kind": "python",
            "path": ".",
            "definition_sha256": "sha256:" + "d" * 64,
            "adapter_sha256": "sha256:" + "e" * 64,
            "versions": {"python": "3.12.4", "packages": "sha256:" + "f" * 64},
            "lockfile_sha256": None,
        }
    ],
    "drivers": [],
}

FLAGGED_RESULT = {
    "flagged": True,
    "matches": [
        {"file": "a/b.py", "line": 3, "rule_id": "AWS Access Key", "risk_tier": "high"}
    ],
}

CLEAN_RESULT = {"flagged": False, "matches": []}


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _provenance_checker_source(call_log):
    return (
        "import copy\n"
        "\n"
        "CALL_LOG = " + repr(str(call_log)) + "\n"
        "STORED_SECRET_SCAN = " + repr(STORED_SECRET_SCAN) + "\n"
        "VERIFICATION_REPORT = " + repr(VERIFICATION_REPORT) + "\n"
        "LICENSE_SCAN = " + repr(LICENSE_SCAN) + "\n"
        "PROVENANCE_KEY = " + repr(PROVENANCE_KEY) + "\n"
        "\n"
        "\n"
        "class _Record(dict):\n"
        "    def __getattr__(self, name):\n"
        "        try:\n"
        "            return self[name]\n"
        "        except KeyError:\n"
        "            raise AttributeError(name)\n"
        "\n"
        "\n"
        "def _log(line):\n"
        "    with open(CALL_LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(line + '\\n')\n"
        "\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key ' + str(component_id))\n"
        "    return None\n"
        "\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key ' + str(component_id))\n"
        "    return _Record(copy.deepcopy(PROVENANCE_KEY))\n"
        "\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance ' + str(component_id))\n"
        "    return {\n"
        "        'hit': True,\n"
        "        'reason': None,\n"
        "        'verification_report': copy.deepcopy(VERIFICATION_REPORT),\n"
        "        'license_scan': copy.deepcopy(LICENSE_SCAN),\n"
        "        'secret_scan': copy.deepcopy(STORED_SECRET_SCAN),\n"
        "        'environment_changes': [],\n"
        "    }\n"
        "\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance ' + str(component_id))\n"
        "    return {\n"
        "        'hit': False,\n"
        "        'sealed': False,\n"
        "        'reason': 'not_sealed',\n"
        "        'verification_report': None,\n"
        "        'license_scan': None,\n"
        "        'secret_scan': None,\n"
        "        'owners': None,\n"
        "        'source_hash': None,\n"
        "        'written_at': None,\n"
        "    }\n"
    )


def _secret_scanner_source(scan_log, mode):
    return (
        "SCAN_LOG = " + repr(str(scan_log)) + "\n"
        "MODE = " + repr(mode) + "\n"
        "FLAGGED_RESULT = " + repr(FLAGGED_RESULT) + "\n"
        "CLEAN_RESULT = " + repr(CLEAN_RESULT) + "\n"
        "\n"
        "\n"
        "def scan(repo_root):\n"
        "    with open(SCAN_LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(str(repo_root) + '\\n')\n"
        "    if MODE == 'raise':\n"
        "        raise RuntimeError('boom')\n"
        "    if MODE == 'flagged':\n"
        "        return {'flagged': FLAGGED_RESULT['flagged'], 'matches': [dict(m) for m in FLAGGED_RESULT['matches']]}\n"
        "    return {'flagged': False, 'matches': []}\n"
        "\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'secret_scanner@0.0.0'\n"
    )


def _impact_analyzer_source():
    return (
        "class ImpactedComponent:\n"
        "    def __init__(self, component_id, reason, via, guarantee_ids=None):\n"
        "        self.component_id = component_id\n"
        "        self.reason = reason\n"
        "        self.via = via\n"
        "        self.guarantee_ids = guarantee_ids\n"
        "\n"
        "    def __getitem__(self, key):\n"
        "        return getattr(self, key)\n"
        "\n"
        "    def to_dict(self):\n"
        "        d = {'component_id': self.component_id, 'reason': self.reason, 'via': self.via}\n"
        "        if self.reason == 'transitive-guarantee':\n"
        "            d['guarantee_ids'] = list(self.guarantee_ids or [])\n"
        "        return d\n"
        "\n"
        "\n"
        "class BlastRadiusReport:\n"
        "    def __init__(self, impacted, precondition_error):\n"
        "        self.impacted = impacted\n"
        "        self.precondition_error = precondition_error\n"
        "\n"
        "    def __getitem__(self, key):\n"
        "        if key in ('impacted', 'precondition_error'):\n"
        "            return getattr(self, key)\n"
        "        raise KeyError(key)\n"
        "\n"
        "    def get(self, key, default=None):\n"
        "        try:\n"
        "            return self[key]\n"
        "        except KeyError:\n"
        "            return default\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'impacted': [i.to_dict() for i in self.impacted],\n"
        "                'precondition_error': self.precondition_error}\n"
        "\n"
        "\n"
        "def compute_blast_radius(changed_ids, repo_root):\n"
        "    return BlastRadiusReport([], 'spec-linter reported 1 hard failure')\n"
    )


def _build_corpus(repo_root):
    comp = repo_root / "specs" / "components" / "plain"
    _write(
        comp / "component.md",
        "---\n"
        "id: comp-plain\n"
        "title: Plain\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Plain\n"
        "\n"
        "A plain, unsealed fixture component.\n",
    )
    _write(
        comp / "requirements" / "R-PLAIN-001.md",
        "# R-PLAIN-001\n"
        "\n"
        "**R-PLAIN-001** — The component MUST do something plain.\n",
    )
    _write(
        comp / "acceptance" / "AC-PLAIN-001.md",
        "# AC-PLAIN-001\n"
        "\n"
        "Covers: R-PLAIN-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given nothing\n"
        "When something plain happens\n"
        "Then it is plain\n"
        "```\n",
    )


@pytest.fixture
def make_repo(tmp_path):
    def _make(scan_mode="clean", with_impact_analyzer=False):
        repo_root = tmp_path / "repo"
        repo_root.mkdir()
        scan_log = tmp_path / "scan.log"
        call_log = tmp_path / "checker.log"
        _build_corpus(repo_root)
        _write(
            repo_root / "gen" / "provenance-checker" / "provenance_checker.py",
            _provenance_checker_source(call_log),
        )
        _write(
            repo_root / "gen" / "secret-scanner" / "secret_scanner.py",
            _secret_scanner_source(scan_log, scan_mode),
        )
        if with_impact_analyzer:
            _write(
                repo_root / "gen" / "impact-analyzer" / "impact_analyzer.py",
                _impact_analyzer_source(),
            )
        return repo_root, scan_log

    return _make


def _scan_calls(scan_log):
    if not scan_log.exists():
        return []
    return [line for line in scan_log.read_text(encoding="utf-8").splitlines() if line != ""]


def _as_plain(value):
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, dict):
        return {k: _as_plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_as_plain(v) for v in value]
    to_dict = getattr(value, "to_dict", None)
    if callable(to_dict):
        return _as_plain(to_dict())
    return value


def test_clean_fresh_scan_is_ready_and_stored_scan_is_ignored(make_repo):
    repo_root, scan_log = make_repo("clean")

    report = provenance_tracker.check_readiness(repo_root)

    assert field(report, "ready") is True
    assert list(field(report, "not_ready_reasons")) == []
    assert _scan_calls(scan_log) == [str(repo_root)]
    assert _as_plain(field(report, "secret_scan")) == {"flagged": False, "matches": []}

    components = field(report, "components")
    plain = components["comp-plain"]
    assert _as_plain(field(plain, "secret_scan")) == STORED_SECRET_SCAN


def test_flagged_fresh_scan_makes_report_not_ready(make_repo):
    repo_root, scan_log = make_repo("flagged")

    report = provenance_tracker.check_readiness(repo_root)

    assert field(report, "ready") is False
    assert list(field(report, "not_ready_reasons")) == [
        "secret_scan flagged: a/b.py:3 AWS Access Key"
    ]
    assert _scan_calls(scan_log) == [str(repo_root)]


def test_failing_scan_is_reported_unavailable_and_not_raised(make_repo):
    repo_root, scan_log = make_repo("raise")

    report = provenance_tracker.check_readiness(repo_root)

    assert field(report, "secret_scan") is None
    assert field(report, "ready") is False
    assert list(field(report, "not_ready_reasons")) == [
        "secret_scan unavailable: RuntimeError: boom"
    ]


def test_precondition_error_never_calls_the_scanner(make_repo):
    repo_root, scan_log = make_repo("clean", with_impact_analyzer=True)

    report = provenance_tracker.check_readiness(repo_root, ["comp-plain"])

    assert _scan_calls(scan_log) == []
    assert field(report, "secret_scan") is None