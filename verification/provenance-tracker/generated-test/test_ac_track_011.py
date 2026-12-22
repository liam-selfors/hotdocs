# hotdocs-criterion: sha256:7bb36843fcc465f924039af66b7e75046bb29045264e5b7d044eccf4c1e879d3
"""AC-TRACK-011: check_readiness resolves impact-analyzer (and every other
dependency) relative to the repo_root it was called with, never reusing a
module loaded for a different repo_root earlier in the same process."""

import pytest

import provenance_tracker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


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
        "# " + component_id + "\n"
        "\n"
        "Fixture component.\n"
    )


def _impact_analyzer_source(log_path, impacted_ids):
    return (
        "LOG = " + repr(str(log_path)) + "\n"
        "IDS = " + repr(list(impacted_ids)) + "\n"
        "\n"
        "\n"
        "def compute_blast_radius(changed_ids, repo_root):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(str(repo_root) + '\\n')\n"
        "    impacted = []\n"
        "    for cid in IDS:\n"
        "        impacted.append({'component_id': cid, 'reason': 'transitive-interface', 'via': 'comp-seed'})\n"
        "    return {'impacted': impacted, 'precondition_error': None}\n"
    )


def _provenance_checker_source(log_path):
    return (
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def _log(line):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(line + '\\n')\n"
        "\n"
        "\n"
        "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:' + 'a' * 64\n"
        "        self.spec_bundle_parts = {'spec': 'sha256:' + 'b' * 64, 'dependency_code': 'sha256:' + 'c' * 64}\n"
        "        self.gate_versions = {\n"
        "            'compiler': 'criterion-compiler@1.0.0',\n"
        "            'generated_test': 'generated_test@1.0.0',\n"
        "            'verifier': 'verifier-orchestrator@2.0.0',\n"
        "            'license_scanner': 'license_scanner@4.0.0-no-reference-corpus',\n"
        "            'secret_scanner': 'secret_scanner@0.0.0',\n"
        "            'generator': 'generator@3.0.0+v11',\n"
        "        }\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key ' + component_id + ' ' + str(repo_root))\n"
        "    return None\n"
        "\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key ' + component_id + ' ' + str(repo_root))\n"
        "    return _Key()\n"
        "\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance ' + component_id + ' ' + str(repo_root))\n"
        "    return {\n"
        "        'hit': True,\n"
        "        'reason': None,\n"
        "        'verification_report': {'overall': 'pass', 'requirement_results': {}},\n"
        "        'license_scan': {'blocked': False},\n"
        "        'secret_scan': None,\n"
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


def _secret_scanner_source(log_path):
    return (
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def scan(repo_root):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(str(repo_root) + '\\n')\n"
        "    return {'flagged': False, 'matches': []}\n"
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


def _build_repo(root, logs, label, impacted_ids):
    root.mkdir(parents=True, exist_ok=True)
    for cid in ["comp-seed"] + list(impacted_ids):
        slug = cid[len("comp-"):]
        _write(root / "specs" / "components" / slug / "component.md", _component_md(cid))
    impact_log = logs / (label + "-impact.log")
    _write(
        root / "gen" / "impact-analyzer" / "impact_analyzer.py",
        _impact_analyzer_source(impact_log, impacted_ids),
    )
    _write(
        root / "gen" / "provenance-checker" / "provenance_checker.py",
        _provenance_checker_source(logs / (label + "-checker.log")),
    )
    _write(
        root / "gen" / "secret-scanner" / "secret_scanner.py",
        _secret_scanner_source(logs / (label + "-secret.log")),
    )
    return impact_log


def _read_lines(path):
    if not path.exists():
        return []
    return [ln for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]


A_IDS = ["comp-apple-only", "comp-apricot-only"]
B_IDS = ["comp-banana-only", "comp-blueberry-only"]


@pytest.mark.parametrize("order", ["ab", "ba"])
def test_each_call_uses_its_own_repo_root_impact_analyzer(tmp_path, order):
    logs = tmp_path / "logs"
    logs.mkdir()
    root_a = tmp_path / "repo-a"
    root_b = tmp_path / "repo-b"
    log_a = _build_repo(root_a, logs, "a", A_IDS)
    log_b = _build_repo(root_b, logs, "b", B_IDS)

    results = {}
    for which in order:
        root = root_a if which == "a" else root_b
        results[which] = provenance_tracker.check_readiness(root, changed_ids=["comp-seed"])

    # Each fake was called exactly once, with its own repo_root.
    a_calls = _read_lines(log_a)
    b_calls = _read_lines(log_b)
    assert len(a_calls) == 1, a_calls
    assert len(b_calls) == 1, b_calls
    assert a_calls[0] == str(root_a)
    assert b_calls[0] == str(root_b)

    for which, own_ids, other_ids in (("a", A_IDS, B_IDS), ("b", B_IDS, A_IDS)):
        result = results[which]
        assert field(result, "scope") == "blast-radius"
        components = field(result, "components")
        keys = set(components.keys())
        assert keys == set(own_ids), (which, keys)
        assert not (keys & set(other_ids)), (which, keys)