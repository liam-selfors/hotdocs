# hotdocs-criterion: sha256:037e7fdbcfa90b1a8d1d380604c84744176bdca738e9c434efe55996b2c14210
"""AC-TRACK-011: check_readiness resolves impact-analyzer relative to each
call's own repo_root, never reusing a prior module loaded for another
repo_root in the same process (R-TRACK-011, D111, D199)."""

from pathlib import Path

import pytest

import provenance_tracker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


PROVENANCE_CHECKER_SRC = (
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
    "    return None\n"
    "\n"
    "\n"
    "def current_provenance_key(component_id, repo_root):\n"
    "    return _Key()\n"
    "\n"
    "\n"
    "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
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


def secret_scanner_src(log_path):
    return (
        "def scan(repo_root):\n"
        "    with open(" + repr(str(log_path)) + ", 'a', encoding='utf-8') as fh:\n"
        "        fh.write(str(repo_root) + '\\n')\n"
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
        "def gate_version(repo_root):\n"
        "    return 'ss@1'\n"
    )


def impact_analyzer_src(log_path, tag, impacted):
    return (
        "def compute_blast_radius(changed_ids, repo_root):\n"
        "    with open(" + repr(str(log_path)) + ", 'a', encoding='utf-8') as fh:\n"
        "        fh.write(" + repr(tag) + " + ' ' + str(repo_root) + '\\n')\n"
        "    return {\n"
        "        'impacted': " + repr(impacted) + ",\n"
        "        'precondition_error': None,\n"
        "    }\n"
    )


def write_component(repo_root, slug):
    d = repo_root / "specs" / "components" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / "component.md").write_text(
        "---\n"
        "id: comp-" + slug + "\n"
        "title: " + slug + "\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "sealed: true\n"
        "source_path: legacy/" + slug + "/\n"
        "---\n"
        "\n"
        "# " + slug + "\n",
        encoding="utf-8",
    )


def write_module(repo_root, slug, source):
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (slug.replace("-", "_") + ".py")).write_text(source, encoding="utf-8")


def build_repo(root, logs, tag, own_slug):
    root.mkdir(parents=True)
    write_component(root, "shared")
    write_component(root, own_slug)
    impacted = [
        {"component_id": "comp-shared", "reason": "direct", "via": None},
        {
            "component_id": "comp-" + own_slug,
            "reason": "transitive-interface",
            "via": "comp-shared",
        },
    ]
    impact_log = logs / ("impact_" + tag + ".log")
    write_module(root, "impact-analyzer", impact_analyzer_src(impact_log, tag, impacted))
    write_module(root, "provenance-checker", PROVENANCE_CHECKER_SRC)
    write_module(root, "secret-scanner", secret_scanner_src(logs / ("secret_" + tag + ".log")))
    return impact_log


def read_lines(path):
    if not path.exists():
        return []
    return [line for line in path.read_text(encoding="utf-8").splitlines() if line]


@pytest.mark.parametrize("order", ["ab", "ba"])
def test_each_repo_root_uses_its_own_impact_analyzer(tmp_path, order):
    logs = tmp_path / "logs"
    logs.mkdir()
    repo_a = tmp_path / "repo_a"
    repo_b = tmp_path / "repo_b"
    log_a = build_repo(repo_a, logs, "A", "apricot")
    log_b = build_repo(repo_b, logs, "B", "blueberry")

    roots = {"a": repo_a, "b": repo_b}
    results = {}
    for key in order:
        results[key] = provenance_tracker.check_readiness(
            roots[key], changed_ids=["comp-shared"]
        )

    # Each fake ran exactly once, for its own repo_root only.
    lines_a = read_lines(log_a)
    lines_b = read_lines(log_b)
    assert len(lines_a) == 1, lines_a
    assert len(lines_b) == 1, lines_b
    assert lines_a[0] == "A " + str(repo_a)
    assert lines_b[0] == "B " + str(repo_b)

    expected = {
        "a": ("comp-apricot", "comp-blueberry"),
        "b": ("comp-blueberry", "comp-apricot"),
    }
    for key, (own, other) in expected.items():
        report = results[key]
        assert field(report, "scope") == "blast-radius"
        components = field(report, "components")
        ids = set(components.keys())
        assert own in ids, (key, ids)
        assert "comp-shared" in ids, (key, ids)
        assert other not in ids, (key, ids)
        for reason in field(report, "not_ready_reasons"):
            assert other not in reason, (key, reason)