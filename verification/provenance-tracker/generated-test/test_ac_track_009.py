# hotdocs-criterion: sha256:5e9d539db95f740b14d73d99b3efcff87888b715955be8cf7ae0d86faf29eea3
import json
from pathlib import Path

import pytest

import provenance_tracker


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


DEFAULT_GATE_VERSIONS = {
    "compiler": "criterion-compiler@1.0.0",
    "generated_test": "generated_test@1.0.0",
    "verifier": "verifier-orchestrator@2.0.0",
    "license_scanner": "license_scanner@4.0.3+9f2c41ab07de",
    "secret_scanner": "secret_scanner@0.0.0",
    "generator": "generator@3.0.0+v11",
}


def passing_report(component_id, requirement_results=None):
    if requirement_results is None:
        requirement_results = {"R-FOO-001": "pass"}
    criteria = []
    n = 0
    for rid, res in requirement_results.items():
        n += 1
        entry = {
            "id": "AC-FOO-" + str(n).zfill(3),
            "covers": rid,
            "kind": "compiled",
            "result": res,
        }
        if res == "fail":
            entry["failure_detail"] = {"message": "failed", "expected": 1, "actual": 2}
            entry["failure_origin"] = "implementation"
        criteria.append(entry)
    overall = "fail" if any(v == "fail" for v in requirement_results.values()) else "pass"
    return {
        "component_id": component_id,
        "criteria": criteria,
        "requirement_results": dict(requirement_results),
        "interface_drift": False,
        "mutation_score": 0.92,
        "mutation_error": None,
        "assets": [{"kind": "python", "path": ".", "definition_sha256": None,
                    "adapter_sha256": "sha256:" + "a" * 64,
                    "versions": {"python": "3.12.4"}, "lockfile_sha256": None}],
        "drivers": [],
        "overall": overall,
    }


def license_scan(component_id, blocked=False):
    return {
        "component_id": component_id,
        "gate_version": "license_scanner@4.0.3+9f2c41ab07de",
        "evaluated": True,
        "reason": None,
        "similarity_score": 0.9 if blocked else 0.1,
        "block_threshold": 0.70,
        "blocked": blocked,
        "matches": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def stored_secret_scan():
    return {
        "scope": "full",
        "gate_version": "secret_scanner@0.0.0",
        "flagged": False,
        "matches": [],
        "allowed": [],
        "unused_allowlist_entries": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def hit(component_id, requirement_results=None, blocked=False):
    return {
        "hit": True,
        "reason": None,
        "verification_report": passing_report(component_id, requirement_results),
        "license_scan": license_scan(component_id, blocked),
        "secret_scan": stored_secret_scan(),
        "environment_changes": [],
    }


def miss():
    return {
        "hit": False,
        "reason": "no manifest",
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
        "environment_changes": [],
    }


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def write_component(repo_root, slug):
    text = (
        "---\n"
        "id: comp-" + slug + "\n"
        "title: " + slug.capitalize() + "\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "sealed: true\n"
        "source_path: legacy/" + slug + "/\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# " + slug.capitalize() + "\n"
    )
    write(repo_root / "specs" / "components" / slug / "component.md", text)


def write_checker(repo_root, log_path, results, default,
                  key_hash="sha256:" + "1" * 64, key_gv=None):
    if key_gv is None:
        key_gv = dict(DEFAULT_GATE_VERSIONS)
    src = (
        "import copy\n"
        "import json\n"
        "RESULTS = " + repr(results) + "\n"
        "DEFAULT = " + repr(default) + "\n"
        "KEY_HASH = " + repr(key_hash) + "\n"
        "KEY_GV = " + repr(key_gv) + "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def _log(entry):\n"
        "    with open(LOG, 'a') as fh:\n"
        "        fh.write(json.dumps(entry) + '\\n')\n"
        "\n"
        "class ProvenanceKey:\n"
        "    def __init__(self, spec_bundle_hash, spec_bundle_parts, gate_versions, assets, drivers):\n"
        "        self.spec_bundle_hash = spec_bundle_hash\n"
        "        self.spec_bundle_parts = spec_bundle_parts\n"
        "        self.gate_versions = gate_versions\n"
        "        self.assets = assets\n"
        "        self.drivers = drivers\n"
        "    def __getitem__(self, name):\n"
        "        return getattr(self, name)\n"
        "    def get(self, name, default=None):\n"
        "        return getattr(self, name, default)\n"
        "    def to_dict(self):\n"
        "        return {'spec_bundle_hash': self.spec_bundle_hash,\n"
        "                'spec_bundle_parts': self.spec_bundle_parts,\n"
        "                'gate_versions': self.gate_versions,\n"
        "                'assets': self.assets, 'drivers': self.drivers}\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log({'fn': 'current_sealed_key', 'id': component_id})\n"
        "    return None\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log({'fn': 'current_provenance_key', 'id': component_id})\n"
        "    return ProvenanceKey(\n"
        "        KEY_HASH,\n"
        "        {'spec': 'sha256:' + 'a' * 64, 'dependency_code': 'sha256:' + 'b' * 64},\n"
        "        dict(KEY_GV),\n"
        "        [{'kind': 'python', 'path': '.', 'definition_sha256': None,\n"
        "          'adapter_sha256': 'sha256:' + 'c' * 64,\n"
        "          'versions': {'python': '3.12.4'}, 'lockfile_sha256': None}],\n"
        "        [],\n"
        "    )\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log({'fn': 'check_provenance', 'id': component_id,\n"
        "          'hash': spec_bundle_hash, 'gv': dict(gate_versions)})\n"
        "    return copy.deepcopy(RESULTS.get(component_id, DEFAULT))\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log({'fn': 'check_sealed_provenance', 'id': component_id})\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed',\n"
        "            'verification_report': None, 'license_scan': None,\n"
        "            'secret_scan': None, 'owners': None, 'source_hash': None,\n"
        "            'written_at': None}\n"
    )
    write(repo_root / "gen" / "provenance-checker" / "provenance_checker.py", src)


def write_impact_analyzer(repo_root, log_path, impacted, precondition_error=None):
    src = (
        "LOG = " + repr(str(log_path)) + "\n"
        "IMPACTED = " + repr(impacted) + "\n"
        "PRECONDITION = " + repr(precondition_error) + "\n"
        "\n"
        "class ImpactedComponent:\n"
        "    def __init__(self, component_id, reason, via, guarantee_ids=None):\n"
        "        self.component_id = component_id\n"
        "        self.reason = reason\n"
        "        self.via = via\n"
        "        self.guarantee_ids = guarantee_ids\n"
        "    def __getitem__(self, name):\n"
        "        return getattr(self, name)\n"
        "    def get(self, name, default=None):\n"
        "        return getattr(self, name, default)\n"
        "    def to_dict(self):\n"
        "        d = {'component_id': self.component_id, 'reason': self.reason, 'via': self.via}\n"
        "        if self.reason == 'transitive-guarantee':\n"
        "            d['guarantee_ids'] = self.guarantee_ids\n"
        "        return d\n"
        "\n"
        "class BlastRadiusReport:\n"
        "    def __init__(self, impacted, precondition_error):\n"
        "        self.impacted = impacted\n"
        "        self.precondition_error = precondition_error\n"
        "    def __getitem__(self, name):\n"
        "        return getattr(self, name)\n"
        "    def get(self, name, default=None):\n"
        "        return getattr(self, name, default)\n"
        "    def to_dict(self):\n"
        "        return {'impacted': [i.to_dict() for i in self.impacted],\n"
        "                'precondition_error': self.precondition_error}\n"
        "\n"
        "def compute_blast_radius(changed_ids, repo_root):\n"
        "    with open(LOG, 'a') as fh:\n"
        "        fh.write('compute_blast_radius ' + ','.join(changed_ids) + '\\n')\n"
        "    return BlastRadiusReport([ImpactedComponent(**d) for d in IMPACTED], PRECONDITION)\n"
    )
    write(repo_root / "gen" / "impact-analyzer" / "impact_analyzer.py", src)


def write_gate_runner(repo_root, log_path):
    src = (
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def _make(name):\n"
        "    def f(*args, **kwargs):\n"
        "        with open(LOG, 'a') as fh:\n"
        "            fh.write(name + '\\n')\n"
        "        return {}\n"
        "    return f\n"
        "\n"
        "def __getattr__(name):\n"
        "    if name.startswith('__'):\n"
        "        raise AttributeError(name)\n"
        "    return _make(name)\n"
        "\n"
        "run_gates = _make('run_gates')\n"
        "run_component_gates = _make('run_component_gates')\n"
        "generate = _make('generate')\n"
    )
    write(repo_root / "gen" / "component-gate-runner" / "component_gate_runner.py", src)


def write_secret_scanner(repo_root, log_path):
    src = (
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def scan(repo_root):\n"
        "    with open(LOG, 'a') as fh:\n"
        "        fh.write(str(repo_root) + '\\n')\n"
        "    return {'flagged': False, 'matches': []}\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'secret_scanner@0.0.0'\n"
    )
    write(repo_root / "gen" / "secret-scanner" / "secret_scanner.py", src)


def read_lines(path):
    if not Path(path).exists():
        return []
    return [line for line in Path(path).read_text().splitlines() if line.strip()]


def checker_calls(path, fn):
    out = []
    for line in read_lines(path):
        entry = json.loads(line)
        if entry.get("fn") == fn:
            out.append(entry)
    return out


@pytest.fixture
def env(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    (repo_root / "specs" / "components").mkdir(parents=True)
    logs = tmp_path / "logs"
    logs.mkdir()
    paths = {
        "checker": logs / "checker.log",
        "impact": logs / "impact.log",
        "gate": logs / "gate.log",
        "secret": logs / "secret.log",
    }
    write_gate_runner(repo_root, paths["gate"])
    write_secret_scanner(repo_root, paths["secret"])
    return repo_root, paths


# ---------------------------------------------------------------------------
# Scenario 1: blast radius of two, one hit one miss
# ---------------------------------------------------------------------------

def test_blast_radius_hit_and_miss(env):
    repo_root, logs = env
    write_component(repo_root, "alpha")
    write_component(repo_root, "beta")
    write_impact_analyzer(
        repo_root, logs["impact"],
        [
            {"component_id": "comp-alpha", "reason": "direct", "via": None, "guarantee_ids": None},
            {"component_id": "comp-beta", "reason": "transitive-interface", "via": "comp-alpha",
             "guarantee_ids": None},
        ],
    )
    write_checker(repo_root, logs["checker"],
                  {"comp-alpha": hit("comp-alpha"), "comp-beta": miss()},
                  miss())

    report = provenance_tracker.check_readiness(repo_root, changed_ids=["comp-alpha"])

    assert field(report, "scope") == "blast-radius"
    components = field(report, "components")
    assert set(components.keys()) == {"comp-alpha", "comp-beta"}
    assert len(components) == 2
    reasons = field(report, "not_ready_reasons")
    assert any("comp-beta" in r for r in reasons)
    assert field(report, "ready") is False
    assert read_lines(logs["gate"]) == []
    checked = {e["id"] for e in checker_calls(logs["checker"], "check_provenance")}
    assert checked == {"comp-alpha", "comp-beta"}


# ---------------------------------------------------------------------------
# Scenario 2: precondition_error from impact-analyzer
# ---------------------------------------------------------------------------

def test_precondition_error_blocks_everything(env):
    repo_root, logs = env
    write_component(repo_root, "alpha")
    err = "corpus did not pass spec-linter cleanly: 6 fail-severity finding(s)"
    write_impact_analyzer(repo_root, logs["impact"], [], err)
    write_checker(repo_root, logs["checker"], {}, hit("comp-alpha"))

    report = provenance_tracker.check_readiness(repo_root, changed_ids=["comp-alpha"])

    assert field(report, "ready") is False
    assert list(field(report, "not_ready_reasons")) == ["blast radius unavailable: " + err]
    assert len(field(report, "components")) == 0
    assert checker_calls(logs["checker"], "check_provenance") == []
    assert read_lines(logs["gate"]) == []
    assert read_lines(logs["secret"]) == []


# ---------------------------------------------------------------------------
# Scenario 3: no changed_ids → whole corpus
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("changed", [None, []])
def test_whole_corpus_checks_every_component(env, changed):
    repo_root, logs = env
    write_component(repo_root, "alpha")
    write_component(repo_root, "beta")
    write_checker(repo_root, logs["checker"],
                  {"comp-alpha": hit("comp-alpha"), "comp-beta": hit("comp-beta")},
                  miss())

    if changed is None:
        report = provenance_tracker.check_readiness(repo_root)
    else:
        report = provenance_tracker.check_readiness(repo_root, changed_ids=changed)

    assert field(report, "scope") == "whole-corpus"
    checked = {e["id"] for e in checker_calls(logs["checker"], "check_provenance")}
    assert checked == {"comp-alpha", "comp-beta"}
    assert set(field(report, "components").keys()) == {"comp-alpha", "comp-beta"}
    assert read_lines(logs["impact"]) == []
    assert read_lines(logs["gate"]) == []


# ---------------------------------------------------------------------------
# Scenario 4: empty corpus, no gen/ → tool's own provenance-checker
# ---------------------------------------------------------------------------

def test_empty_corpus_without_gen_is_ready(tmp_path):
    repo_root = tmp_path / "empty-repo"
    (repo_root / "specs" / "components").mkdir(parents=True)
    assert not (repo_root / "gen").exists()

    report = provenance_tracker.check_readiness(repo_root)

    assert field(report, "ready") is True
    assert field(report, "scope") == "whole-corpus"
    assert len(field(report, "components")) == 0
    assert list(field(report, "not_ready_reasons")) == []


# ---------------------------------------------------------------------------
# Scenario 5: hit with failing verification_report
# ---------------------------------------------------------------------------

def test_hit_with_failing_verification_is_not_ready(env):
    repo_root, logs = env
    write_component(repo_root, "alpha")
    write_checker(repo_root, logs["checker"],
                  {"comp-alpha": hit("comp-alpha", {"R-FOO-001": "pass", "R-FOO-002": "fail"})},
                  miss())

    report = provenance_tracker.check_readiness(repo_root)

    assert field(report, "ready") is False
    entries = [r for r in field(report, "not_ready_reasons") if "comp-alpha" in r]
    assert len(entries) >= 1
    entry = entries[0]
    assert "verification" in entry
    assert "R-FOO-002" in entry
    assert "R-FOO-001" not in entry
    assert read_lines(logs["gate"]) == []


# ---------------------------------------------------------------------------
# Scenario 6: hit with blocked license_scan
# ---------------------------------------------------------------------------

def test_hit_with_blocked_license_scan_is_not_ready(env):
    repo_root, logs = env
    write_component(repo_root, "alpha")
    write_checker(repo_root, logs["checker"],
                  {"comp-alpha": hit("comp-alpha", {"R-FOO-001": "pass"}, blocked=True)},
                  miss())

    report = provenance_tracker.check_readiness(repo_root)

    assert field(report, "ready") is False
    entries = [r for r in field(report, "not_ready_reasons") if "comp-alpha" in r]
    assert len(entries) >= 1
    assert any("license_scan" in e for e in entries)
    assert read_lines(logs["gate"]) == []


# ---------------------------------------------------------------------------
# Scenario 7: key values passed through unchanged
# ---------------------------------------------------------------------------

def test_provenance_key_passed_through_unchanged(env):
    repo_root, logs = env
    write_component(repo_root, "alpha")
    write_component(repo_root, "beta")
    write_checker(repo_root, logs["checker"],
                  {"comp-alpha": hit("comp-alpha"), "comp-beta": hit("comp-beta")},
                  miss(),
                  key_hash="sha256:k1",
                  key_gv={"verifier": "v@1"})

    provenance_tracker.check_readiness(repo_root)

    calls = checker_calls(logs["checker"], "check_provenance")
    assert {c["id"] for c in calls} == {"comp-alpha", "comp-beta"}
    for c in calls:
        assert c["hash"] == "sha256:k1"
        assert c["gv"] == {"verifier": "v@1"}
    assert read_lines(logs["gate"]) == []