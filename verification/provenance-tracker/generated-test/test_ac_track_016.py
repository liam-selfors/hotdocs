# hotdocs-criterion: sha256:c9066e8d1d902912b3502f0adb516c54c54211678c9c4b72d29253e30ef60452
"""AC-TRACK-016: check_readiness judges secrets by one fresh repository scan
(secret-scanner's scan(repo_root)), never by a component's stored secret_scan."""

from pathlib import Path

import provenance_tracker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


CLEAN = {"flagged": False, "matches": []}
FLAGGED = {
    "flagged": True,
    "matches": [
        {"file": "a/b.py", "line": 3, "rule_id": "AWS Access Key", "risk_tier": "high"}
    ],
}
STORED_SECRET_SCAN = {"flagged": True, "matches": []}


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _build_corpus(repo_root):
    comp_dir = repo_root / "specs" / "components" / "plain"
    _write(
        comp_dir / "component.md",
        "---\n"
        "id: comp-plain\n"
        "title: Plain Component\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Plain Component\n"
        "\n"
        "A plain, unsealed fixture component.\n",
    )
    _write(
        comp_dir / "requirements" / "R-PLAIN-001.md",
        "# R-PLAIN-001\n\n**R-PLAIN-001** - The component MUST exist.\n",
    )
    _write(
        comp_dir / "acceptance" / "AC-PLAIN-001.md",
        "# AC-PLAIN-001\n\nCovers: R-PLAIN-001\nKind: compiled\n\n"
        "```gherkin\nGiven nothing\nWhen nothing happens\nThen nothing changes\n```\n",
    )
    _write(comp_dir / "constraints.md", "# Constraints\n\nNone.\n")


def _write_provenance_checker(repo_root):
    verification_report = {
        "component_id": "comp-plain",
        "criteria": [
            {"id": "AC-PLAIN-001", "covers": "R-PLAIN-001", "kind": "compiled", "result": "pass"}
        ],
        "requirement_results": {"R-PLAIN-001": "pass"},
        "interface_drift": False,
        "mutation_score": 1.0,
        "mutation_error": None,
        "assets": [],
        "drivers": [],
        "overall": "pass",
    }
    hit_result = {
        "hit": True,
        "reason": None,
        "verification_report": verification_report,
        "license_scan": {"blocked": False},
        "secret_scan": STORED_SECRET_SCAN,
        "environment_changes": [],
    }
    gate_versions = {
        "compiler": "criterion-compiler@1.0.0",
        "generated_test": "generated_test@1.0.0",
        "verifier": "verifier-orchestrator@2.0.0",
        "license_scanner": "license_scanner@4.0.3+9f2c41ab07de",
        "secret_scanner": "secret_scanner@0.0.0",
        "generator": "generator@3.0.0+v11",
    }
    source = (
        "import copy\n"
        "\n"
        "HIT_RESULT = " + repr(hit_result) + "\n"
        "GATE_VERSIONS = " + repr(gate_versions) + "\n"
        "\n"
        "\n"
        "class ProvenanceKey:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:' + '0' * 64\n"
        "        self.spec_bundle_parts = {'spec': 'sha256:' + '1' * 64, 'dependency_code': 'sha256:' + '2' * 64}\n"
        "        self.gate_versions = dict(GATE_VERSIONS)\n"
        "        self.assets = [{'kind': 'python', 'path': '.', 'definition_sha256': None,\n"
        "                        'adapter_sha256': 'sha256:' + '3' * 64,\n"
        "                        'versions': {'python': '3.12.4'}, 'lockfile_sha256': None}]\n"
        "        self.drivers = []\n"
        "\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    return None\n"
        "\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    return ProvenanceKey()\n"
        "\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    return copy.deepcopy(HIT_RESULT)\n"
        "\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed',\n"
        "            'verification_report': None, 'license_scan': None, 'secret_scan': None,\n"
        "            'owners': None, 'source_hash': None, 'written_at': None}\n"
    )
    _write(repo_root / "gen" / "provenance-checker" / "provenance_checker.py", source)


def _write_capability_verifier(repo_root):
    source = (
        "GATE_VERSION = 'capability_scenario_verifier@4.0.0'\n"
        "\n"
        "\n"
        "class UnknownCapabilityError(ValueError):\n"
        "    pass\n"
        "\n"
        "\n"
        "class ModelRequiredError(ValueError):\n"
        "    pass\n"
        "\n"
        "\n"
        "def check_capability_provenance(capability_id, repo_root):\n"
        "    return {'hit': True, 'capability_scenario_report': {capability_id: {'overall': 'pass', 'scenarios': []}}}\n"
        "\n"
        "\n"
        "def run_capability_gates(capability_id, repo_root, model=None, seed=0, llm_backend=None):\n"
        "    return check_capability_provenance(capability_id, repo_root)\n"
        "\n"
        "\n"
        "def run_capability_scenarios(blast_radius, repo_root, judge=None, test_author=None):\n"
        "    return {}\n"
    )
    _write(
        repo_root / "gen" / "capability-scenario-verifier" / "capability_scenario_verifier.py",
        source,
    )


def _write_secret_scanner(repo_root, log_path, mode):
    source = (
        "LOG = " + repr(str(log_path)) + "\n"
        "MODE = " + repr(mode) + "\n"
        "CLEAN = " + repr(CLEAN) + "\n"
        "FLAGGED = " + repr(FLAGGED) + "\n"
        "\n"
        "\n"
        "def scan(repo_root):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(str(repo_root) + '\\n')\n"
        "    if MODE == 'raise':\n"
        "        raise RuntimeError('boom')\n"
        "    if MODE == 'flagged':\n"
        "        return {'flagged': FLAGGED['flagged'], 'matches': [dict(m) for m in FLAGGED['matches']]}\n"
        "    return {'flagged': CLEAN['flagged'], 'matches': []}\n"
        "\n"
        "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    return {'flagged': False, 'matches': []}\n"
        "\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'secret_scanner@0.0.0'\n"
        "\n"
        "\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    )
    _write(repo_root / "gen" / "secret-scanner" / "secret_scanner.py", source)


def _write_impact_analyzer_precondition_error(repo_root):
    source = (
        "import dataclasses\n"
        "\n"
        "\n"
        "@dataclasses.dataclass\n"
        "class ImpactedComponent:\n"
        "    component_id: str\n"
        "    reason: str\n"
        "    via: object = None\n"
        "    guarantee_ids: object = None\n"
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
        "@dataclasses.dataclass\n"
        "class BlastRadiusReport:\n"
        "    impacted: list\n"
        "    precondition_error: object = None\n"
        "\n"
        "    def __getitem__(self, key):\n"
        "        return getattr(self, key)\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'impacted': [i.to_dict() for i in self.impacted],\n"
        "                'precondition_error': self.precondition_error}\n"
        "\n"
        "\n"
        "def compute_blast_radius(changed_ids, repo_root):\n"
        "    return BlastRadiusReport(impacted=[], precondition_error='spec-linter reported hard failures')\n"
    )
    _write(repo_root / "gen" / "impact-analyzer" / "impact_analyzer.py", source)


def _setup(tmp_path, mode):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "scan.log"
    _build_corpus(repo_root)
    _write_provenance_checker(repo_root)
    _write_capability_verifier(repo_root)
    _write_secret_scanner(repo_root, log_path, mode)
    return repo_root, log_path


def _log_lines(log_path):
    if not log_path.exists():
        return []
    return [line for line in log_path.read_text(encoding="utf-8").splitlines() if line != ""]


def test_clean_fresh_scan_is_reported_and_stored_scan_ignored(tmp_path):
    repo_root, log_path = _setup(tmp_path, "clean")

    report = provenance_tracker.check_readiness(repo_root)

    assert field(report, "ready") is True
    assert list(field(report, "not_ready_reasons")) == []
    assert _log_lines(log_path) == [str(repo_root)]
    assert field(report, "secret_scan") == {"flagged": False, "matches": []}
    components = field(report, "components")
    assert field(components["comp-plain"], "secret_scan") == {"flagged": True, "matches": []}


def test_flagged_fresh_scan_makes_report_not_ready(tmp_path):
    repo_root, log_path = _setup(tmp_path, "flagged")

    report = provenance_tracker.check_readiness(repo_root)

    assert field(report, "ready") is False
    assert list(field(report, "not_ready_reasons")) == [
        "secret_scan flagged: a/b.py:3 AWS Access Key"
    ]
    assert _log_lines(log_path) == [str(repo_root)]


def test_failed_scan_is_reported_unavailable_without_raising(tmp_path):
    repo_root, log_path = _setup(tmp_path, "raise")

    report = provenance_tracker.check_readiness(repo_root)

    assert field(report, "secret_scan") is None
    assert field(report, "ready") is False
    assert list(field(report, "not_ready_reasons")) == [
        "secret_scan unavailable: RuntimeError: boom"
    ]


def test_precondition_error_never_calls_scan(tmp_path):
    repo_root, log_path = _setup(tmp_path, "clean")
    _write_impact_analyzer_precondition_error(repo_root)

    report = provenance_tracker.check_readiness(repo_root, changed_ids=["comp-plain"])

    assert _log_lines(log_path) == []
    assert field(report, "secret_scan") is None