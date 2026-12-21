# hotdocs-criterion: sha256:ca9d23d872cd4f68ac539a5a6f51776f4513802b8c74470e4689beae5f0c98ba
import json
from pathlib import Path

import pytest

import provenance_tracker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


CHANGED_VAR = "VAR-SHARED-TRIGGER"

IMPACTED_A = ["comp-alpha-only-one", "comp-alpha-only-two"]
IMPACTED_B = ["comp-bravo-only-one", "comp-bravo-only-two", "comp-bravo-only-three"]


def _impact_analyzer_source(impacted_ids, log_path):
    return (
        "import dataclasses\n"
        "from pathlib import Path\n"
        "\n"
        "LOG_PATH = " + repr(str(log_path)) + "\n"
        "IMPACTED_IDS = " + repr(sorted(impacted_ids)) + "\n"
        "CHANGED_VAR = " + repr(CHANGED_VAR) + "\n"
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
        "    def get(self, key, default=None):\n"
        "        return getattr(self, key, default)\n"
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
        "    def get(self, key, default=None):\n"
        "        return getattr(self, key, default)\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'impacted': [e.to_dict() for e in self.impacted],\n"
        "                'precondition_error': self.precondition_error}\n"
        "\n"
        "\n"
        "def compute_blast_radius(changed_ids, repo_root):\n"
        "    with open(LOG_PATH, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(str(repo_root) + '\\n')\n"
        "    impacted = [ImpactedComponent(component_id=cid, reason='transitive-var', via=CHANGED_VAR)\n"
        "                for cid in IMPACTED_IDS]\n"
        "    return BlastRadiusReport(impacted=impacted, precondition_error=None)\n"
    )


def _provenance_checker_source(log_path):
    return (
        "from pathlib import Path\n"
        "\n"
        "LOG_PATH = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def _log(line):\n"
        "    with open(LOG_PATH, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(line + '\\n')\n"
        "\n"
        "\n"
        "def _slug(component_id):\n"
        "    return component_id[5:] if component_id.startswith('comp-') else component_id\n"
        "\n"
        "\n"
        "class ProvenanceKey:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:' + '0' * 64\n"
        "        self.spec_bundle_parts = {'spec': 'sha256:' + '0' * 64, 'dependency_code': 'sha256:' + '0' * 64}\n"
        "        self.gate_versions = {\n"
        "            'compiler': 'criterion-compiler@1.0.0',\n"
        "            'generated_test': 'generated_test@1.0.0',\n"
        "            'verifier': 'verifier-orchestrator@2.0.0',\n"
        "            'license_scanner': 'license_scanner@4.0.0-no-reference-corpus',\n"
        "            'secret_scanner': 'secret_scanner@0.0.0',\n"
        "            'generator': 'generator@3.0.0+v11',\n"
        "        }\n"
        "        self.assets = [{'kind': 'python', 'path': '.', 'definition_sha256': None,\n"
        "                        'adapter_sha256': 'sha256:' + '0' * 64,\n"
        "                        'versions': {'python': '3.12.4'}, 'lockfile_sha256': None}]\n"
        "        self.drivers = []\n"
        "\n"
        "\n"
        "class SealedKey:\n"
        "    def __init__(self, component_id):\n"
        "        self.owners = ['pipeline-team']\n"
        "        self.source_path = 'legacy/' + _slug(component_id) + '/'\n"
        "        self.source_hash = 'sha256:' + '0' * 64\n"
        "        self.verifier_version = 'verifier-orchestrator@2.0.0'\n"
        "\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key ' + component_id + ' ' + str(repo_root))\n"
        "    return ProvenanceKey()\n"
        "\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key ' + component_id + ' ' + str(repo_root))\n"
        "    return SealedKey(component_id)\n"
        "\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance ' + component_id + ' ' + str(repo_root))\n"
        "    return {\n"
        "        'hit': True,\n"
        "        'reason': None,\n"
        "        'verification_report': {'component_id': component_id, 'criteria': [],\n"
        "                                'requirement_results': {}, 'overall': 'pass'},\n"
        "        'license_scan': {'component_id': component_id,\n"
        "                         'gate_version': 'license_scanner@4.0.0-no-reference-corpus',\n"
        "                         'evaluated': False, 'reason': 'no-reference-corpus',\n"
        "                         'similarity_score': None, 'block_threshold': None,\n"
        "                         'blocked': False, 'matches': [], 'notified': False,\n"
        "                         'notification_delivery_error': None, 'cache_hit': False},\n"
        "        'secret_scan': {'scope': 'full', 'gate_version': 'secret_scanner@0.0.0',\n"
        "                        'flagged': False, 'matches': [], 'allowed': [], 'digests': [],\n"
        "                        'unused_allowlist_entries': [], 'notified': False,\n"
        "                        'notification_delivery_error': None, 'cache_hit': False},\n"
        "        'environment_changes': [],\n"
        "    }\n"
        "\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance ' + component_id + ' ' + str(repo_root))\n"
        "    return {\n"
        "        'hit': True,\n"
        "        'sealed': True,\n"
        "        'reason': None,\n"
        "        'verification_report': {'overall': 'pass'},\n"
        "        'license_scan': None,\n"
        "        'secret_scan': None,\n"
        "        'owners': ['pipeline-team'],\n"
        "        'source_hash': 'sha256:' + '0' * 64,\n"
        "        'written_at': '2026-11-02T00:00:00Z',\n"
        "    }\n"
    )


def _capability_verifier_source(log_path):
    return (
        "LOG_PATH = " + repr(str(log_path)) + "\n"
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
        "def _log(line):\n"
        "    with open(LOG_PATH, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(line + '\\n')\n"
        "\n"
        "\n"
        "def run_capability_scenarios(blast_radius, repo_root, judge=None, test_author=None):\n"
        "    _log('run_capability_scenarios ' + str(repo_root))\n"
        "    return {}\n"
        "\n"
        "\n"
        "def check_capability_provenance(capability_id, repo_root):\n"
        "    _log('check_capability_provenance ' + capability_id + ' ' + str(repo_root))\n"
        "    return {'hit': True, 'capability_scenario_report': {capability_id: {'overall': 'pass', 'scenarios': []}}}\n"
        "\n"
        "\n"
        "def run_capability_gates(capability_id, repo_root, model=None, seed=0, llm_backend=None):\n"
        "    _log('run_capability_gates ' + capability_id + ' ' + str(repo_root))\n"
        "    return {'hit': True, 'capability_scenario_report': {capability_id: {'overall': 'pass', 'scenarios': []}}}\n"
    )


def _secret_scanner_source(log_path):
    return (
        "LOG_PATH = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def scan(repo_root):\n"
        "    with open(LOG_PATH, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(str(repo_root) + '\\n')\n"
        "    return {'flagged': False, 'matches': []}\n"
        "\n"
        "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    return {'flagged': False, 'matches': []}\n"
        "\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'secret_scanner@0.0.0'\n"
    )


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _component_md(component_id):
    slug = component_id[len("comp-"):]
    return (
        "---\n"
        "id: " + component_id + "\n"
        "title: Fixture " + slug + "\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "sealed: true\n"
        "source_path: legacy/" + slug + "/\n"
        "---\n"
        "\n"
        "# Fixture " + slug + "\n"
    )


def _build_repo(root, impacted_ids, logs):
    root.mkdir(parents=True, exist_ok=True)
    _write(root / "gen" / "impact-analyzer" / "impact_analyzer.py",
           _impact_analyzer_source(impacted_ids, logs["impact"]))
    _write(root / "gen" / "provenance-checker" / "provenance_checker.py",
           _provenance_checker_source(logs["provcheck"]))
    _write(root / "gen" / "capability-scenario-verifier" / "capability_scenario_verifier.py",
           _capability_verifier_source(logs["capability"]))
    _write(root / "gen" / "secret-scanner" / "secret_scanner.py",
           _secret_scanner_source(logs["secret"]))
    for cid in impacted_ids:
        slug = cid[len("comp-"):]
        _write(root / "specs" / "components" / slug / "component.md", _component_md(cid))
    _write(root / "specs" / "vars" / (CHANGED_VAR + ".md"),
           "---\n"
           "id: " + CHANGED_VAR + "\n"
           "title: Shared trigger var\n"
           "status: draft\n"
           "owners: [pipeline-team]\n"
           "---\n"
           "\n"
           "# " + CHANGED_VAR + "\n")


def _read_lines(path):
    if not path.exists():
        return []
    return [l for l in path.read_text(encoding="utf-8").splitlines() if l]


@pytest.mark.parametrize("order", ["a_first", "b_first"])
def test_check_readiness_resolves_impact_analyzer_per_repo_root(tmp_path, order):
    logs_a = {k: tmp_path / "logs" / ("a_" + k + ".log") for k in ("impact", "provcheck", "capability", "secret")}
    logs_b = {k: tmp_path / "logs" / ("b_" + k + ".log") for k in ("impact", "provcheck", "capability", "secret")}
    (tmp_path / "logs").mkdir()

    repo_a = tmp_path / "repo_a"
    repo_b = tmp_path / "repo_b"
    _build_repo(repo_a, IMPACTED_A, logs_a)
    _build_repo(repo_b, IMPACTED_B, logs_b)

    calls = [(repo_a, IMPACTED_A, IMPACTED_B, logs_a), (repo_b, IMPACTED_B, IMPACTED_A, logs_b)]
    if order == "b_first":
        calls.reverse()

    for repo_root, own_ids, other_ids, own_logs in calls:
        report = provenance_tracker.check_readiness(repo_root, [CHANGED_VAR])

        assert field(report, "scope") == "blast-radius"

        components = field(report, "components")
        keys = set(components.keys())
        assert keys == set(own_ids), (
            "components for " + str(repo_root) + " were " + repr(sorted(keys))
            + ", expected " + repr(sorted(own_ids))
        )
        for other in other_ids:
            assert other not in keys

        reasons = field(report, "not_ready_reasons") or []
        joined = json.dumps(list(reasons))
        for other in other_ids:
            assert other not in joined
        assert "precondition" not in joined.lower()

        impact_lines = _read_lines(own_logs["impact"])
        assert len(impact_lines) >= 1
        assert all(Path(l).resolve() == repo_root.resolve() for l in impact_lines)

    # Each repo_root's fake ran exactly for its own call, never for the other's.
    a_impact = _read_lines(logs_a["impact"])
    b_impact = _read_lines(logs_b["impact"])
    assert len(a_impact) >= 1 and len(b_impact) >= 1
    assert all(Path(l).resolve() == repo_a.resolve() for l in a_impact)
    assert all(Path(l).resolve() == repo_b.resolve() for l in b_impact)