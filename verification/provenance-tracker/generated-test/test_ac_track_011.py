# hotdocs-criterion: sha256:2242875cda6cc2a4d6434fb8a0911ae2d269dd969cfb8c15bbbe033bf3979180
"""AC-TRACK-011: check_readiness resolves impact-analyzer (and every other
dependency) relative to the repo_root it was called with, never reusing a
prior sys.modules entry across two different repo_root calls in one process.
"""

from pathlib import Path

import pytest

import provenance_tracker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _impact_analyzer_source(log_path, tag, ids):
    return (
        "import dataclasses\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "TAG = " + repr(tag) + "\n"
        "IDS = " + repr(list(ids)) + "\n"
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
        "        d = dict(component_id=self.component_id, reason=self.reason, via=self.via)\n"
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
        "        return dict(\n"
        "            impacted=[i.to_dict() for i in self.impacted],\n"
        "            precondition_error=self.precondition_error,\n"
        "        )\n"
        "\n"
        "\n"
        "def compute_blast_radius(changed_ids, repo_root):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(TAG + '\\t' + str(repo_root) + '\\n')\n"
        "    impacted = [ImpactedComponent(component_id=IDS[0], reason='direct', via=None)]\n"
        "    for cid in IDS[1:]:\n"
        "        impacted.append(ImpactedComponent(\n"
        "            component_id=cid, reason='transitive-interface', via=IDS[0]))\n"
        "    return BlastRadiusReport(impacted=impacted, precondition_error=None)\n"
    )


def _provenance_checker_source(log_path, tag):
    return (
        "LOG = " + repr(str(log_path)) + "\n"
        "TAG = " + repr(tag) + "\n"
        "\n"
        "\n"
        "def _log(name, component_id, repo_root):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(TAG + '\\t' + name + '\\t' + str(component_id) + '\\t' + str(repo_root) + '\\n')\n"
        "\n"
        "\n"
        "class ProvenanceKey:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:' + 'a' * 64\n"
        "        self.spec_bundle_parts = dict(spec='sha256:' + 'b' * 64, dependency_code='sha256:' + 'c' * 64)\n"
        "        self.gate_versions = dict(\n"
        "            compiler='criterion-compiler@1.0.0',\n"
        "            generated_test='generated_test@1.0.0',\n"
        "            verifier='verifier-orchestrator@2.0.0',\n"
        "            license_scanner='license_scanner@4.0.3+' + TAG,\n"
        "            secret_scanner='secret_scanner@0.0.0',\n"
        "            generator='generator@3.0.0+v11',\n"
        "        )\n"
        "        self.assets = [dict(kind='python', path='.', definition_sha256=None,\n"
        "                            adapter_sha256='sha256:' + 'd' * 64,\n"
        "                            versions=dict(python='3.12.4'), lockfile_sha256=None)]\n"
        "        self.drivers = []\n"
        "\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key', component_id, repo_root)\n"
        "    return None\n"
        "\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key', component_id, repo_root)\n"
        "    return ProvenanceKey()\n"
        "\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance', component_id, repo_root)\n"
        "    rid = 'R-' + component_id.upper() + '-001'\n"
        "    return dict(\n"
        "        hit=True,\n"
        "        reason=None,\n"
        "        verification_report=dict(\n"
        "            component_id=component_id,\n"
        "            criteria=[dict(id='AC-X-001', covers=rid, kind='compiled', result='pass')],\n"
        "            requirement_results={rid: 'pass'},\n"
        "            interface_drift=False,\n"
        "            mutation_score=0.9,\n"
        "            mutation_error=None,\n"
        "            assets=[],\n"
        "            drivers=[],\n"
        "            overall='pass',\n"
        "        ),\n"
        "        license_scan=dict(\n"
        "            component_id=component_id,\n"
        "            gate_version='license_scanner@4.0.3+' + TAG,\n"
        "            evaluated=True,\n"
        "            reason=None,\n"
        "            similarity_score=0.1,\n"
        "            block_threshold=0.7,\n"
        "            blocked=False,\n"
        "            matches=[],\n"
        "            notified=False,\n"
        "            notification_delivery_error=None,\n"
        "            cache_hit=False,\n"
        "        ),\n"
        "        secret_scan=dict(\n"
        "            scope='full',\n"
        "            gate_version='secret_scanner@0.0.0',\n"
        "            flagged=False,\n"
        "            matches=[],\n"
        "            allowed=[],\n"
        "            unused_allowlist_entries=[],\n"
        "            notified=False,\n"
        "            notification_delivery_error=None,\n"
        "            cache_hit=False,\n"
        "        ),\n"
        "        environment_changes=[],\n"
        "    )\n"
        "\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance', component_id, repo_root)\n"
        "    return dict(hit=False, sealed=False, reason='not_sealed', verification_report=None,\n"
        "                license_scan=None, secret_scan=None, owners=None, source_hash=None,\n"
        "                written_at=None)\n"
    )


def _capability_verifier_source(log_path, tag):
    return (
        "LOG = " + repr(str(log_path)) + "\n"
        "TAG = " + repr(tag) + "\n"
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
        "def _log(name, capability_id, repo_root):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(TAG + '\\t' + name + '\\t' + str(capability_id) + '\\t' + str(repo_root) + '\\n')\n"
        "\n"
        "\n"
        "def run_capability_scenarios(blast_radius, repo_root, judge=None, test_author=None):\n"
        "    _log('run_capability_scenarios', '', repo_root)\n"
        "    return {}\n"
        "\n"
        "\n"
        "def check_capability_provenance(capability_id, repo_root):\n"
        "    _log('check_capability_provenance', capability_id, repo_root)\n"
        "    return dict(hit=True, capability_scenario_report={\n"
        "        capability_id: dict(overall='pass', scenarios=[])})\n"
        "\n"
        "\n"
        "def run_capability_gates(capability_id, repo_root, model=None, seed=0, llm_backend=None):\n"
        "    _log('run_capability_gates', capability_id, repo_root)\n"
        "    return dict(hit=True, capability_scenario_report={\n"
        "        capability_id: dict(overall='pass', scenarios=[])})\n"
    )


def _secret_scanner_source(log_path):
    return (
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def scan(repo_root):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(str(repo_root) + '\\n')\n"
        "    return dict(flagged=False, matches=[])\n"
        "\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'secret_scanner@0.0.0'\n"
    )


def _build_repo(root, tag, ids):
    root.mkdir(parents=True, exist_ok=True)
    logs = {
        "impact": root / "impact.log",
        "provcheck": root / "provcheck.log",
        "capability": root / "capability.log",
        "secret": root / "secret.log",
    }
    _write(root / "gen" / "impact-analyzer" / "impact_analyzer.py",
           _impact_analyzer_source(logs["impact"], tag, ids))
    _write(root / "gen" / "provenance-checker" / "provenance_checker.py",
           _provenance_checker_source(logs["provcheck"], tag))
    _write(root / "gen" / "capability-scenario-verifier" / "capability_scenario_verifier.py",
           _capability_verifier_source(logs["capability"], tag))
    _write(root / "gen" / "secret-scanner" / "secret_scanner.py",
           _secret_scanner_source(logs["secret"]))
    return logs


def _read_lines(path):
    if not path.is_file():
        return []
    return [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


@pytest.mark.parametrize("order", ["alpha-first", "beta-first"])
def test_each_repo_root_uses_its_own_impact_analyzer(tmp_path, order):
    alpha_ids = ["comp-alphaonly-one", "comp-alphaonly-two"]
    beta_ids = ["comp-betaonly-uno", "comp-betaonly-dos", "comp-betaonly-tres"]

    repo_alpha = tmp_path / "repo-alpha"
    repo_beta = tmp_path / "repo-beta"
    logs_alpha = _build_repo(repo_alpha, "alpha", alpha_ids)
    logs_beta = _build_repo(repo_beta, "beta", beta_ids)

    plan = [
        ("alpha", repo_alpha, alpha_ids, logs_alpha),
        ("beta", repo_beta, beta_ids, logs_beta),
    ]
    if order == "beta-first":
        plan.reverse()

    results = {}
    for tag, repo, ids, _logs in plan:
        results[tag] = provenance_tracker.check_readiness(repo, changed_ids=[ids[0]])

    expectations = {
        "alpha": (repo_alpha, alpha_ids, beta_ids, logs_alpha),
        "beta": (repo_beta, beta_ids, alpha_ids, logs_beta),
    }

    for tag, (repo, own_ids, other_ids, logs) in expectations.items():
        report = results[tag]

        assert field(report, "scope") == "blast-radius"

        components = field(report, "components")
        keys = set(components.keys())
        assert keys == set(own_ids), (
            tag + " result's components " + repr(sorted(keys))
            + " do not match its own repo_root's fake impact-analyzer ids "
            + repr(sorted(own_ids))
        )
        assert not (keys & set(other_ids)), (
            tag + " result leaked the other repo_root's impacted ids: "
            + repr(sorted(keys & set(other_ids)))
        )

        # Each component's check came from this repo_root's own provenance-checker
        # fake, copied verbatim.
        for cid in own_ids:
            entry = components[cid]
            license_scan = field(entry, "license_scan")
            assert field(license_scan, "gate_version") == "license_scanner@4.0.3+" + tag

        # This repo_root's own impact-analyzer fake ran, called with this repo_root.
        impact_lines = _read_lines(logs["impact"])
        assert impact_lines, tag + "'s own fake impact-analyzer was never called"
        for line in impact_lines:
            line_tag, called_root = line.split("\t", 1)
            assert line_tag == tag
            assert Path(called_root).resolve() == repo.resolve()