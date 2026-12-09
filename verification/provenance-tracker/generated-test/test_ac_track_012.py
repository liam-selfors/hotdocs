# hotdocs-criterion: sha256:577a654e3a202258b570c65534f56122e9afdb6cdb8ed467c38b7c91d4d311ca
"""AC-TRACK-012: check_readiness reads dict-shaped dependency results.

Given a dict-shaped (never object-shaped) fake provenance-checker result
and a dict-shaped fake impact-analyzer impacted entry, check_readiness
reads hit/component_id/etc. correctly from the dict shape and does not
raise AttributeError.
"""

from pathlib import Path

import provenance_tracker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _log_lines(path):
    if not path.is_file():
        return []
    return [line for line in path.read_text(encoding="utf-8").splitlines() if line]


def _build_repo(repo_root, log_path, hit):
    repo_root = Path(repo_root)

    # Minimal spec corpus: one generated (non-sealed) component.
    _write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "A fixture component.\n",
    )
    _write(
        repo_root / "specs" / "components" / "foo" / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n\n**R-FOO-001** — Foo MUST exist.\n",
    )
    _write(
        repo_root / "specs" / "components" / "foo" / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: llm-judge\n\nFoo exists.\n",
    )

    log_repr = repr(str(log_path))

    # Fake provenance-checker: every result it returns that R-TRACK-012
    # names is dict-shaped; ProvenanceKey is an attribute object, as documented.
    if hit:
        result_src = (
            "    return {\n"
            "        'hit': True,\n"
            "        'reason': None,\n"
            "        'verification_report': {\n"
            "            'component_id': component_id,\n"
            "            'criteria': [{'id': 'AC-FOO-001', 'covers': 'R-FOO-001', 'kind': 'compiled', 'result': 'pass'}],\n"
            "            'requirement_results': {'R-FOO-001': 'pass'},\n"
            "            'interface_drift': False,\n"
            "            'mutation_score': 0.9,\n"
            "            'mutation_error': None,\n"
            "            'assets': [],\n"
            "            'drivers': [],\n"
            "            'overall': 'pass',\n"
            "        },\n"
            "        'license_scan': {\n"
            "            'component_id': component_id,\n"
            "            'gate_version': 'license_scanner@4.0.3+9f2c41ab07de',\n"
            "            'evaluated': True,\n"
            "            'reason': None,\n"
            "            'similarity_score': 0.1,\n"
            "            'block_threshold': 0.7,\n"
            "            'blocked': False,\n"
            "            'matches': [],\n"
            "            'notified': False,\n"
            "            'notification_delivery_error': None,\n"
            "            'cache_hit': False,\n"
            "        },\n"
            "        'secret_scan': {\n"
            "            'scope': 'full',\n"
            "            'gate_version': 'secret_scanner@3.1.0+detect-secrets.1.5.0',\n"
            "            'flagged': False,\n"
            "            'matches': [],\n"
            "            'allowed': [],\n"
            "            'unused_allowlist_entries': [],\n"
            "            'notified': False,\n"
            "            'notification_delivery_error': None,\n"
            "            'cache_hit': False,\n"
            "        },\n"
            "        'environment_changes': [],\n"
            "    }\n"
        )
    else:
        result_src = (
            "    return {\n"
            "        'hit': False,\n"
            "        'reason': 'no manifest',\n"
            "        'verification_report': None,\n"
            "        'license_scan': None,\n"
            "        'secret_scan': None,\n"
            "        'environment_changes': [],\n"
            "    }\n"
        )

    checker_src = (
        "LOG = " + log_repr + "\n"
        "\n"
        "def _log(line):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(line + '\\n')\n"
        "\n"
        "class ProvenanceKey:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:' + 'a' * 64\n"
        "        self.spec_bundle_parts = {'spec': 'sha256:' + 'b' * 64, 'dependency_code': 'sha256:' + 'c' * 64}\n"
        "        self.gate_versions = {\n"
        "            'compiler': 'criterion-compiler@1.0.0',\n"
        "            'generated_test': 'generated_test@1.0.0',\n"
        "            'verifier': 'verifier-orchestrator@2.0.0',\n"
        "            'license_scanner': 'license_scanner@4.0.3+9f2c41ab07de',\n"
        "            'secret_scanner': 'secret_scanner@0.0.0',\n"
        "            'generator': 'generator@3.0.0+v11',\n"
        "        }\n"
        "        self.assets = [{'kind': 'python', 'path': '.', 'definition_sha256': None,\n"
        "                        'adapter_sha256': 'sha256:' + 'd' * 64,\n"
        "                        'versions': {'python': '3.12.4'}, 'lockfile_sha256': None}]\n"
        "        self.drivers = []\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key ' + str(component_id))\n"
        "    return None\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key ' + str(component_id))\n"
        "    return ProvenanceKey()\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance ' + str(component_id))\n"
        + result_src +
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
    _write(repo_root / "gen" / "provenance-checker" / "provenance_checker.py", checker_src)

    # Fake impact-analyzer: dict-shaped report and dict-shaped impacted entry.
    impact_src = (
        "LOG = " + log_repr + "\n"
        "\n"
        "def compute_blast_radius(changed_ids, repo_root):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write('compute_blast_radius ' + ','.join(changed_ids) + '\\n')\n"
        "    return {\n"
        "        'impacted': [\n"
        "            {'component_id': 'comp-foo', 'reason': 'direct', 'via': None, 'guarantee_ids': None},\n"
        "        ],\n"
        "        'precondition_error': None,\n"
        "    }\n"
    )
    _write(repo_root / "gen" / "impact-analyzer" / "impact_analyzer.py", impact_src)

    # Fake capability-scenario-verifier (harmless if never called).
    cap_src = (
        "LOG = " + log_repr + "\n"
        "GATE_VERSION = 'capability_scenario_verifier@4.0.0'\n"
        "\n"
        "class UnknownCapabilityError(ValueError):\n"
        "    pass\n"
        "\n"
        "class ModelRequiredError(ValueError):\n"
        "    pass\n"
        "\n"
        "def _log(line):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(line + '\\n')\n"
        "\n"
        "def _hit(capability_id):\n"
        "    return {'hit': True, 'capability_scenario_report': {capability_id: {'overall': 'pass', 'scenarios': []}}}\n"
        "\n"
        "def check_capability_provenance(capability_id, repo_root):\n"
        "    _log('check_capability_provenance ' + str(capability_id))\n"
        "    return _hit(capability_id)\n"
        "\n"
        "def run_capability_gates(capability_id, repo_root, model=None, seed=0, llm_backend=None):\n"
        "    _log('run_capability_gates ' + str(capability_id))\n"
        "    return _hit(capability_id)\n"
        "\n"
        "def run_capability_scenarios(blast_radius, repo_root, judge=None, test_author=None):\n"
        "    _log('run_capability_scenarios')\n"
        "    return {}\n"
    )
    _write(
        repo_root / "gen" / "capability-scenario-verifier" / "capability_scenario_verifier.py",
        cap_src,
    )

    # Secret-scanner stand-in, per the repository-secret-scan fixture rule.
    scan_log = repo_root.parent / (repo_root.name + "-scan.log")
    scanner_src = (
        "SCAN_LOG = " + repr(str(scan_log)) + "\n"
        "\n"
        "def scan(repo_root):\n"
        "    with open(SCAN_LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(str(repo_root) + '\\n')\n"
        "    return {'flagged': False, 'matches': []}\n"
    )
    _write(repo_root / "gen" / "secret-scanner" / "secret_scanner.py", scanner_src)

    return scan_log


def test_dict_shaped_hit_is_read_as_ready(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    scan_log = _build_repo(repo_root, log_path, hit=True)

    try:
        report = provenance_tracker.check_readiness(repo_root, changed_ids=["comp-foo"])
    except AttributeError as exc:  # pragma: no cover - the failure under test
        raise AssertionError(
            "check_readiness raised AttributeError on dict-shaped results: " + repr(exc)
        )

    lines = _log_lines(log_path)
    assert any(line.startswith("compute_blast_radius") for line in lines), lines
    assert "check_provenance comp-foo" in lines, lines

    assert field(report, "scope") == "blast-radius"

    components = field(report, "components")
    assert "comp-foo" in components, components
    entry = components["comp-foo"]
    assert field(entry, "hit") is True
    assert field(entry, "reason") is None

    assert field(report, "ready") is True, field(report, "not_ready_reasons")
    assert list(field(report, "not_ready_reasons")) == []

    assert _log_lines(scan_log) == [str(repo_root)]


def test_dict_shaped_miss_is_read_as_not_ready(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _build_repo(repo_root, log_path, hit=False)

    try:
        report = provenance_tracker.check_readiness(repo_root, changed_ids=["comp-foo"])
    except AttributeError as exc:  # pragma: no cover - the failure under test
        raise AssertionError(
            "check_readiness raised AttributeError on dict-shaped results: " + repr(exc)
        )

    lines = _log_lines(log_path)
    assert "check_provenance comp-foo" in lines, lines

    components = field(report, "components")
    assert "comp-foo" in components, components
    entry = components["comp-foo"]
    assert field(entry, "hit") is False
    assert field(entry, "reason") == "no manifest"

    assert field(report, "ready") is False
    reasons = list(field(report, "not_ready_reasons"))
    assert any("comp-foo" in reason for reason in reasons), reasons