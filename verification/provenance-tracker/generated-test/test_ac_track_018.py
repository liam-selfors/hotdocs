# hotdocs-criterion: sha256:4dd043a0cfcfa36d84df1feac7dbf14aec93ac30fffe89478ba5e0d1c4e28913
import importlib.util
import sys
from pathlib import Path

import provenance_tracker


MSG = "corpus is not lint-clean: specs/components/bar/component.md:12: R-LINT-024: cites D1"

PASSING_HIT = {
    "hit": True,
    "reason": None,
    "verification_report": {"overall": "pass", "requirement_results": {}},
    "license_scan": {"blocked": False},
    "secret_scan": None,
    "environment_changes": [],
}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _component_md(slug):
    return (
        "---\n"
        "id: comp-" + slug + "\n"
        "title: " + slug.capitalize() + " component\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "sealed: true\n"
        "source_path: legacy/" + slug + "/\n"
        "---\n"
        "\n"
        "# " + slug.capitalize() + "\n"
        "\n"
        "A fixture component.\n"
    )


def _provenance_checker_source(log_path):
    return (
        "LOG = " + repr(str(log_path)) + "\n"
        "MSG = " + repr(MSG) + "\n"
        "HIT = " + repr(PASSING_HIT) + "\n"
        "\n"
        "def _log(line):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(line + '\\n')\n"
        "\n"
        "class _ProvenanceKey:\n"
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
        "        self.assets = [{'kind': 'python', 'path': '.', 'definition_sha256': None,\n"
        "                        'adapter_sha256': 'sha256:' + 'd' * 64,\n"
        "                        'versions': {'python': '3.12.4'}, 'lockfile_sha256': None}]\n"
        "        self.drivers = []\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key ' + component_id)\n"
        "    return None\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key ' + component_id)\n"
        "    if component_id == 'comp-bar':\n"
        "        raise Exception(MSG)\n"
        "    return _ProvenanceKey()\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance ' + component_id)\n"
        "    if component_id == 'comp-foo':\n"
        "        return dict(HIT)\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'environment_changes': []}\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance ' + component_id)\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed',\n"
        "            'verification_report': None, 'license_scan': None, 'secret_scan': None,\n"
        "            'owners': None, 'source_hash': None, 'written_at': None}\n"
    )


def _secret_scanner_source(log_path):
    return (
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def scan(repo_root):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(str(repo_root) + '\\n')\n"
        "    return {'flagged': False, 'matches': []}\n"
    )


def test_ac_track_018_unbuildable_bundle_is_reported_not_raised(tmp_path):
    repo_root = tmp_path / "repo"
    logs = tmp_path / "logs"
    logs.mkdir()
    pc_log = logs / "provenance_checker.log"
    ss_log = logs / "secret_scanner.log"

    _write(repo_root / "specs" / "components" / "foo" / "component.md", _component_md("foo"))
    _write(repo_root / "specs" / "components" / "bar" / "component.md", _component_md("bar"))
    _write(
        repo_root / "gen" / "provenance-checker" / "provenance_checker.py",
        _provenance_checker_source(pc_log),
    )
    _write(
        repo_root / "gen" / "secret-scanner" / "secret_scanner.py",
        _secret_scanner_source(ss_log),
    )

    result = provenance_tracker.check_readiness(repo_root)

    components = field(result, "components")
    assert components["comp-foo"] == PASSING_HIT
    assert components["comp-bar"] == {
        "hit": False,
        "reason": "spec bundle unavailable: " + MSG,
    }

    assert field(result, "ready") is False

    reasons = list(field(result, "not_ready_reasons"))
    assert "comp-bar: spec bundle unavailable: " + MSG in reasons
    assert not any("comp-foo" in r for r in reasons), reasons

    # The fake ran: comp-foo was checked through check_provenance, comp-bar never was.
    log_lines = pc_log.read_text(encoding="utf-8").splitlines()
    assert "check_provenance comp-foo" in log_lines
    assert "check_provenance comp-bar" not in log_lines
    assert "current_provenance_key comp-bar" in log_lines