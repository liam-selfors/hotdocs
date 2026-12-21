# hotdocs-criterion: sha256:580a3561c9f4a3c1a75c0de7f9e2fd2ff8499b94ddf9f7902824009df1008671
import json
from pathlib import Path

import pytest

import provenance_tracker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _build_corpus(repo_root):
    _write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "realizes: [P-FOO]\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Foo does foo things.\n",
    )
    _write(
        repo_root / "specs" / "components" / "foo" / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n"
        "\n"
        "**R-FOO-001** - Foo MUST do foo.\n",
    )
    _write(
        repo_root / "specs" / "components" / "foo" / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n"
        "\n"
        "Covers: R-FOO-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given foo\n"
        "When foo runs\n"
        "Then foo is done\n"
        "```\n",
    )
    _write(
        repo_root / "specs" / "components" / "foo" / "constraints.md",
        "# Constraints\n\nNone.\n",
    )
    _write(
        repo_root / "specs" / "product" / "foo.md",
        "---\n"
        "id: P-FOO\n"
        "title: Foo capability\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "---\n"
        "\n"
        "# Foo capability\n"
        "\n"
        "## CS-FOO-001\n"
        "\n"
        "```gherkin\n"
        "Given foo\n"
        "When foo runs\n"
        "Then foo is done\n"
        "```\n",
    )


PROVENANCE_CHECKER_SOURCE = (
    "class ProvenanceKey:\n"
    "    def __init__(self):\n"
    "        self.spec_bundle_hash = 'sha256:' + '0' * 64\n"
    "        self.spec_bundle_parts = {'spec': 'sha256:' + '1' * 64, 'dependency_code': 'sha256:' + '2' * 64}\n"
    "        self.gate_versions = {\n"
    "            'compiler': 'criterion-compiler@1.0.0',\n"
    "            'generated_test': 'generated_test@1.0.0',\n"
    "            'verifier': 'verifier-orchestrator@2.0.0',\n"
    "            'license_scanner': 'license_scanner@4.0.0-no-reference-corpus',\n"
    "            'secret_scanner': 'secret_scanner@0.0.0',\n"
    "            'generator': 'generator@3.0.0+v11',\n"
    "        }\n"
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
    "    return {\n"
    "        'hit': True,\n"
    "        'reason': None,\n"
    "        'verification_report': {\n"
    "            'component_id': component_id,\n"
    "            'criteria': [{'id': 'AC-FOO-001', 'covers': 'R-FOO-001', 'kind': 'generated-test', 'result': 'pass'}],\n"
    "            'requirement_results': {'R-FOO-001': 'pass'},\n"
    "            'interface_drift': False,\n"
    "            'mutation_score': 0.95,\n"
    "            'mutation_error': None,\n"
    "            'mutation_threshold': 0.8,\n"
    "            'mutation_mutants': 20,\n"
    "            'mutation_killed': 19,\n"
    "            'mutation_survivors': [],\n"
    "            'assets': [],\n"
    "            'drivers': [],\n"
    "            'overall': 'pass',\n"
    "        },\n"
    "        'license_scan': {\n"
    "            'component_id': component_id,\n"
    "            'gate_version': 'license_scanner@4.0.0-no-reference-corpus',\n"
    "            'evaluated': False,\n"
    "            'reason': 'no-reference-corpus',\n"
    "            'similarity_score': None,\n"
    "            'block_threshold': None,\n"
    "            'blocked': False,\n"
    "            'matches': [],\n"
    "            'notified': False,\n"
    "            'notification_delivery_error': None,\n"
    "            'cache_hit': False,\n"
    "        },\n"
    "        'secret_scan': {\n"
    "            'scope': 'full',\n"
    "            'gate_version': 'secret_scanner@0.0.0',\n"
    "            'flagged': False,\n"
    "            'matches': [],\n"
    "            'allowed': [],\n"
    "            'digests': [],\n"
    "            'unused_allowlist_entries': [],\n"
    "            'notified': False,\n"
    "            'notification_delivery_error': None,\n"
    "            'cache_hit': False,\n"
    "        },\n"
    "        'environment_changes': [],\n"
    "    }\n"
    "\n"
    "\n"
    "def check_sealed_provenance(component_id, repo_root):\n"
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


def _capability_verifier_source(config_path, log_path):
    return (
        "import json\n"
        "from pathlib import Path\n"
        "\n"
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
        "_CONFIG = " + repr(str(config_path)) + "\n"
        "_LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def _cfg():\n"
        "    return json.loads(Path(_CONFIG).read_text(encoding='utf-8'))\n"
        "\n"
        "\n"
        "def _log(line):\n"
        "    with open(_LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(line + '\\n')\n"
        "\n"
        "\n"
        "def check_capability_provenance(capability_id, repo_root):\n"
        "    _log('check ' + capability_id)\n"
        "    c = _cfg()['check']\n"
        "    return {'hit': c['hit'], 'capability_scenario_report': c['report'] if c['hit'] else None}\n"
        "\n"
        "\n"
        "def run_capability_gates(capability_id, repo_root, model=None, seed=0, llm_backend=None):\n"
        "    _log('gates ' + capability_id + ' ' + repr(model) + ' ' + repr(seed) + ' ' + repr(llm_backend))\n"
        "    g = _cfg()['gates']\n"
        "    return {'hit': g['hit'], 'capability_scenario_report': g['report']}\n"
        "\n"
        "\n"
        "def run_capability_scenarios(blast_radius, repo_root, judge=None, test_author=None):\n"
        "    _log('scenarios')\n"
        "    return {}\n"
    )


def _secret_scanner_source(log_path):
    return (
        "_LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def scan(repo_root):\n"
        "    with open(_LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(str(repo_root) + '\\n')\n"
        "    return {'flagged': False, 'matches': []}\n"
        "\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'secret_scanner@0.0.0'\n"
    )


@pytest.fixture
def env(tmp_path):
    repo_root = tmp_path / "repo"
    logs = tmp_path / "logs"
    logs.mkdir()
    repo_root.mkdir()
    _build_corpus(repo_root)

    config_path = logs / "capability_config.json"
    cap_log = logs / "capability.log"
    scan_log = logs / "secret_scan.log"
    cap_log.write_text("", encoding="utf-8")
    scan_log.write_text("", encoding="utf-8")

    _write(
        repo_root / "gen" / "provenance-checker" / "provenance_checker.py",
        PROVENANCE_CHECKER_SOURCE,
    )
    _write(
        repo_root / "gen" / "capability-scenario-verifier" / "capability_scenario_verifier.py",
        _capability_verifier_source(config_path, cap_log),
    )
    _write(
        repo_root / "gen" / "secret-scanner" / "secret_scanner.py",
        _secret_scanner_source(scan_log),
    )

    def configure(check, gates):
        config_path.write_text(json.dumps({"check": check, "gates": gates}), encoding="utf-8")

    def cap_calls():
        return [l for l in cap_log.read_text(encoding="utf-8").splitlines() if l.strip()]

    return {"repo_root": repo_root, "configure": configure, "cap_calls": cap_calls}


PASS_REPORT = {"P-FOO": {"overall": "pass", "scenarios": [
    {"id": "CS-FOO-001", "kind": "compiled", "result": "pass"}]}}

FAIL_REPORT = {"P-FOO": {"overall": "fail", "scenarios": [
    {"id": "CS-FOO-001", "kind": "compiled", "result": "pass"},
    {"id": "CS-FOO-002", "kind": "llm-judge", "result": "fail"},
    {"id": "CS-FOO-003", "kind": "llm-judge", "result": "skipped"},
    {"id": "CS-FOO-004", "kind": "generated-test", "result": "fail"}]}}

EMPTY_REPORT = {"P-FOO": {"overall": "fail", "scenarios": []}}

EMPTY_REASON = "P-FOO: has no capability scenarios; add a CS- scenario to its file under specs/product/"


def test_passing_capability_gates_make_ready(env):
    env["configure"]({"hit": False, "report": None}, {"hit": True, "report": PASS_REPORT})
    report = provenance_tracker.check_readiness(env["repo_root"], model="claude-x", seed=7)
    assert field(report, "ready") is True
    assert list(field(report, "not_ready_reasons")) == []
    calls = env["cap_calls"]()
    assert "check P-FOO" in calls
    assert "gates P-FOO 'claude-x' 7 None" in calls
    assert "scenarios" not in calls
    assert calls.index("check P-FOO") < calls.index("gates P-FOO 'claude-x' 7 None")


def test_failed_scenarios_listed_in_order(env):
    env["configure"]({"hit": False, "report": None}, {"hit": False, "report": FAIL_REPORT})
    report = provenance_tracker.check_readiness(env["repo_root"], model="claude-x", seed=7)
    assert field(report, "ready") is False
    assert list(field(report, "not_ready_reasons")) == [
        "P-FOO: capability scenarios failed: CS-FOO-002, CS-FOO-004"
    ]
    calls = env["cap_calls"]()
    assert "gates P-FOO 'claude-x' 7 None" in calls
    assert "scenarios" not in calls


def test_empty_scenarios_after_gates(env):
    env["configure"]({"hit": False, "report": None}, {"hit": False, "report": EMPTY_REPORT})
    report = provenance_tracker.check_readiness(env["repo_root"], model="claude-x", seed=7)
    assert field(report, "ready") is False
    assert list(field(report, "not_ready_reasons")) == [EMPTY_REASON]


def test_provenance_hit_short_circuits_gates(env):
    env["configure"]({"hit": True, "report": EMPTY_REPORT}, {"hit": True, "report": PASS_REPORT})
    report = provenance_tracker.check_readiness(env["repo_root"], model="claude-x", seed=7)
    assert list(field(report, "not_ready_reasons")) == [EMPTY_REASON]
    calls = env["cap_calls"]()
    assert "check P-FOO" in calls
    assert not any(c.startswith("gates ") for c in calls)
    assert "scenarios" not in calls


def test_miss_without_model_needs_fresh_run(env):
    env["configure"]({"hit": False, "report": None}, {"hit": True, "report": PASS_REPORT})
    report = provenance_tracker.check_readiness(env["repo_root"], model=None)
    assert field(report, "ready") is False
    assert list(field(report, "not_ready_reasons")) == ["P-FOO: needs a fresh run; pass --model"]
    components = field(report, "components")
    assert "comp-foo" in components
    calls = env["cap_calls"]()
    assert "check P-FOO" in calls
    assert not any(c.startswith("gates ") for c in calls)
    assert "scenarios" not in calls