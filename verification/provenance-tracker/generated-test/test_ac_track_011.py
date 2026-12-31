# hotdocs-criterion: sha256:11068e786b79712731e91b1e546ee3094a8e977339d3e9229b5dde979362ddd3
"""AC-TRACK-011: check_readiness resolves impact-analyzer relative to the
repo_root it was called with, never reusing another repo_root's module
loaded earlier in the same process (R-TRACK-011, D111, D199)."""

import json
from pathlib import Path

import pytest

import provenance_tracker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


ALL_COMPONENTS = ["comp-shared", "comp-alpha-only", "comp-beta-only"]


def _component_md(component_id):
    slug = component_id[len("comp-"):]
    return (
        "---\n"
        "id: " + component_id + "\n"
        "title: " + slug + " fixture\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "sealed: true\n"
        "source_path: legacy/" + slug + "/\n"
        "---\n"
        "\n"
        "# " + component_id + "\n"
        "\n"
        "A fixture component.\n"
    )


def _impact_analyzer_source(log_path, impacted):
    return (
        "import json\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "IMPACTED = " + repr(impacted) + "\n"
        "\n"
        "\n"
        "def compute_blast_radius(changed_ids, repo_root):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps({'repo_root': str(repo_root),"
        " 'changed_ids': list(changed_ids)}) + '\\n')\n"
        "    return {\n"
        "        'impacted': [dict(entry) for entry in IMPACTED],\n"
        "        'precondition_error': None,\n"
        "    }\n"
    )


def _provenance_checker_source(log_path):
    return (
        "import json\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def _log(name, component_id, repo_root):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps({'call': name, 'component_id': component_id,"
        " 'repo_root': str(repo_root)}) + '\\n')\n"
        "\n"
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
        "def _l(component_id):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'gate_version': 'ls@1',\n"
        "        'evaluated': False,\n"
        "        'reason': 'no-reference-corpus',\n"
        "        'similarity_score': None,\n"
        "        'block_threshold': None,\n"
        "        'blocked': False,\n"
        "        'matches': [],\n"
        "        'notified': False,\n"
        "        'notification_delivery_error': None,\n"
        "        'cache_hit': False,\n"
        "    }\n"
        "\n"
        "\n"
        "def _s():\n"
        "    return {\n"
        "        'scope': 'full',\n"
        "        'gate_version': 'ss@1',\n"
        "        'flagged': False,\n"
        "        'matches': [],\n"
        "        'allowed': [],\n"
        "        'digests': [],\n"
        "        'unused_allowlist_entries': [],\n"
        "        'notified': False,\n"
        "        'notification_delivery_error': None,\n"
        "        'cache_hit': False,\n"
        "    }\n"
        "\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key', component_id, repo_root)\n"
        "    return None\n"
        "\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key', component_id, repo_root)\n"
        "    return _Key()\n"
        "\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root,"
        " spec_bundle_parts=None):\n"
        "    _log('check_provenance', component_id, repo_root)\n"
        "    return {\n"
        "        'hit': True,\n"
        "        'reason': None,\n"
        "        'verification_report': _v(component_id),\n"
        "        'license_scan': _l(component_id),\n"
        "        'secret_scan': _s(),\n"
        "        'environment_changes': [],\n"
        "        'environment_error': None,\n"
        "        'code_changes': [],\n"
        "        'notes': [],\n"
        "    }\n"
        "\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance', component_id, repo_root)\n"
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


def _secret_scanner_source(log_path):
    return (
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def scan(repo_root):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(str(repo_root) + '\\n')\n"
        "    return {'flagged': False, 'matches': []}\n"
        "\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'ss@1'\n"
    )


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _build_repo(base, name, impacted):
    repo_root = base / name
    logs = base / ("logs-" + name)
    logs.mkdir(parents=True)
    impact_log = logs / "impact.log"
    prov_log = logs / "provenance.log"
    secret_log = logs / "secret.log"

    for component_id in ALL_COMPONENTS:
        slug = component_id[len("comp-"):]
        _write(
            repo_root / "specs" / "components" / slug / "component.md",
            _component_md(component_id),
        )

    _write(
        repo_root / "gen" / "impact-analyzer" / "impact_analyzer.py",
        _impact_analyzer_source(impact_log, impacted),
    )
    _write(
        repo_root / "gen" / "provenance-checker" / "provenance_checker.py",
        _provenance_checker_source(prov_log),
    )
    _write(
        repo_root / "gen" / "secret-scanner" / "secret_scanner.py",
        _secret_scanner_source(secret_log),
    )
    return repo_root, impact_log


def _read_log(path):
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


IMPACTED_A = [
    {"component_id": "comp-shared", "reason": "direct", "via": None},
    {"component_id": "comp-alpha-only", "reason": "transitive-interface", "via": "comp-shared"},
]
IMPACTED_B = [
    {"component_id": "comp-shared", "reason": "direct", "via": None},
    {"component_id": "comp-beta-only", "reason": "transitive-interface", "via": "comp-shared"},
]


@pytest.mark.parametrize("order", ["a_then_b", "b_then_a"])
def test_ac_track_011_each_repo_root_uses_its_own_impact_analyzer(tmp_path, order):
    repo_a, impact_log_a = _build_repo(tmp_path, "repo-a", IMPACTED_A)
    repo_b, impact_log_b = _build_repo(tmp_path, "repo-b", IMPACTED_B)

    expected = {
        "a": (repo_a, impact_log_a, {"comp-shared", "comp-alpha-only"}, "comp-beta-only"),
        "b": (repo_b, impact_log_b, {"comp-shared", "comp-beta-only"}, "comp-alpha-only"),
    }
    sequence = ["a", "b"] if order == "a_then_b" else ["b", "a"]

    results = {}
    for key in sequence:
        repo_root = expected[key][0]
        results[key] = provenance_tracker.check_readiness(repo_root, ["comp-shared"])

    for key in sequence:
        repo_root, impact_log, want_ids, foreign_id = expected[key]
        report = results[key]

        assert field(report, "scope") == "blast-radius"

        components = field(report, "components")
        got_ids = set(components.keys())
        assert got_ids == want_ids, (
            "check_readiness(" + str(repo_root) + ") reported components "
            + repr(sorted(got_ids)) + ", expected its own fake's "
            + repr(sorted(want_ids))
        )
        assert foreign_id not in got_ids

        calls = _read_log(impact_log)
        assert len(calls) == 1, (
            "expected exactly one call to " + key + "'s fake impact-analyzer, got "
            + repr(calls)
        )
        assert Path(calls[0]["repo_root"]).resolve() == repo_root.resolve()
        assert calls[0]["changed_ids"] == ["comp-shared"]