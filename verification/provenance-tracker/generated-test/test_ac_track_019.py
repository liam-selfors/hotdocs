# hotdocs-criterion: sha256:ff6ca72c2d570df8691244dc7ed54677b04389663cf38f92a2c30a8908d2da79
import json
from pathlib import Path

import provenance_tracker


ENV_CHANGES = ["python: python 3.13.18 -> 3.13.20"]


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def plain(value):
    if value is not None and not isinstance(value, dict) and callable(getattr(value, "to_dict", None)):
        return value.to_dict()
    return value


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_corpus(repo):
    write(
        repo / "specs" / "components" / "foo" / "component.md",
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
    write(
        repo / "specs" / "components" / "foo" / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n"
        "\n"
        "**R-FOO-001** — Foo MUST do foo.\n",
    )
    write(
        repo / "specs" / "components" / "foo" / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n"
        "\n"
        "Covers: R-FOO-001\n"
        "Kind: llm-judge\n"
        "\n"
        "Foo does foo.\n",
    )


def build_fakes(repo, call_log, secret_log, verify_result, scan_result, reason, changes):
    provenance_checker_src = (
        "import types\n"
        "REASON = " + repr(reason) + "\n"
        "CHANGES = " + repr(changes) + "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    return None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    return types.SimpleNamespace(\n"
        "        spec_bundle_hash='sha256:' + '0' * 64,\n"
        "        spec_bundle_parts={'spec': 'sha256:' + '1' * 64, 'dependency_code': 'sha256:' + '2' * 64},\n"
        "        gate_versions={\n"
        "            'compiler': 'criterion-compiler@1.0.0',\n"
        "            'generated_test': 'generated_test@1.0.0',\n"
        "            'verifier': 'verifier-orchestrator@5.0.0',\n"
        "            'license_scanner': 'license_scanner@4.0.0-no-reference-corpus',\n"
        "            'secret_scanner': 'secret_scanner@0.0.0',\n"
        "            'generator': 'generator@3.0.0+v11',\n"
        "        },\n"
        "        assets=[{'kind': 'python', 'path': '.', 'definition_sha256': None,\n"
        "                 'adapter_sha256': 'sha256:' + '3' * 64,\n"
        "                 'versions': {'python': '3.13.20'}, 'lockfile_sha256': None}],\n"
        "        drivers=[],\n"
        "    )\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    return {\n"
        "        'hit': False,\n"
        "        'reason': REASON,\n"
        "        'verification_report': None,\n"
        "        'license_scan': None,\n"
        "        'secret_scan': None,\n"
        "        'environment_changes': list(CHANGES),\n"
        "    }\n"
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
    write(repo / "gen" / "provenance-checker" / "provenance_checker.py", provenance_checker_src)

    verifier_src = (
        "import json\n"
        "LOG = " + repr(str(call_log)) + "\n"
        "RESULT = " + repr(verify_result) + "\n"
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps(['verify', component_id, str(repo_root), judge is None, test_author is None]) + '\\n')\n"
        "    return json.loads(json.dumps(RESULT))\n"
    )
    write(repo / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py", verifier_src)

    license_src = (
        "import json\n"
        "LOG = " + repr(str(call_log)) + "\n"
        "RESULT = " + repr(scan_result) + "\n"
        "def gate_version(repo_root):\n"
        "    return 'license_scanner@4.0.0-no-reference-corpus'\n"
        "def scan(component_id, repo_root):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps(['scan', component_id, str(repo_root)]) + '\\n')\n"
        "    return json.loads(json.dumps(RESULT))\n"
    )
    write(repo / "gen" / "license-scanner" / "license_scanner.py", license_src)

    secret_src = (
        "LOG = " + repr(str(secret_log)) + "\n"
        "def gate_version(repo_root):\n"
        "    return 'secret_scanner@0.0.0'\n"
        "def scan(repo_root):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(str(repo_root) + '\\n')\n"
        "    return {'flagged': False, 'matches': []}\n"
    )
    write(repo / "gen" / "secret-scanner" / "secret_scanner.py", secret_src)


def setup(base, verify_result, scan_result, reason="environment differs", changes=None):
    if changes is None:
        changes = list(ENV_CHANGES)
    repo = base / "repo"
    logs = base / "logs"
    repo.mkdir(parents=True)
    logs.mkdir(parents=True)
    call_log = logs / "calls.log"
    secret_log = logs / "secret.log"
    build_corpus(repo)
    build_fakes(repo, call_log, secret_log, verify_result, scan_result, reason, changes)
    return repo, call_log


def read_calls(call_log):
    if not call_log.exists():
        return []
    return [json.loads(line) for line in call_log.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_rerun_passes_makes_component_ready(tmp_path):
    verify_result = {"overall": "pass", "requirement_results": {}}
    scan_result = {"blocked": False}
    repo, call_log = setup(tmp_path / "s1", verify_result, scan_result)

    report = provenance_tracker.check_readiness(repo, rerun_on_env_drift=True)

    assert field(report, "ready") is True
    assert list(field(report, "not_ready_reasons")) == []

    calls = read_calls(call_log)
    assert len(calls) == 2, calls
    assert calls[0] == ["verify", "comp-foo", str(repo), True, True]
    assert calls[1] == ["scan", "comp-foo", str(repo)]

    entry = field(report, "components")["comp-foo"]
    assert field(entry, "hit") is False
    assert field(entry, "reason") == "environment differs"
    rerun = field(entry, "rerun")
    assert plain(field(rerun, "verification_report")) == {"overall": "pass", "requirement_results": {}}
    assert plain(field(rerun, "license_scan")) == {"blocked": False}


def test_without_flag_nothing_is_rerun(tmp_path):
    verify_result = {"overall": "pass", "requirement_results": {}}
    scan_result = {"blocked": False}
    repo, call_log = setup(tmp_path / "s2", verify_result, scan_result)

    report = provenance_tracker.check_readiness(repo)

    assert field(report, "ready") is False
    assert read_calls(call_log) == []
    assert list(field(report, "not_ready_reasons")) == [
        "comp-foo: environment differs (python: python 3.13.18 -> 3.13.20)"
        " — hotdocs generate comp-foo re-verifies the committed code"
    ]


def test_rerun_verification_fails_with_requirement_ids(tmp_path):
    verify_result = {
        "overall": "fail",
        "requirement_results": {"R-FOO-002": "fail", "R-FOO-001": "fail", "R-FOO-003": "pass"},
    }
    scan_result = {"blocked": False}
    repo, call_log = setup(tmp_path / "s3", verify_result, scan_result)

    report = provenance_tracker.check_readiness(repo, rerun_on_env_drift=True)

    assert field(report, "ready") is False
    assert list(field(report, "not_ready_reasons")) == [
        "comp-foo: environment differs (python: python 3.13.18 -> 3.13.20)"
        " — failed when run again here: verification (R-FOO-001, R-FOO-002)"
    ]


def test_rerun_verification_fails_without_requirement_ids(tmp_path):
    verify_result = {"overall": "fail", "requirement_results": {}}
    scan_result = {"blocked": False}
    repo, call_log = setup(tmp_path / "s4", verify_result, scan_result)

    report = provenance_tracker.check_readiness(repo, rerun_on_env_drift=True)

    assert field(report, "ready") is False
    reasons = list(field(report, "not_ready_reasons"))
    comp_reasons = [r for r in reasons if r.startswith("comp-foo:")]
    assert len(comp_reasons) == 1, reasons
    assert comp_reasons[0].endswith("— failed when run again here: verification")


def test_rerun_license_scan_blocked(tmp_path):
    verify_result = {"overall": "pass", "requirement_results": {}}
    scan_result = {"blocked": True}
    repo, call_log = setup(tmp_path / "s5", verify_result, scan_result)

    report = provenance_tracker.check_readiness(repo, rerun_on_env_drift=True)

    assert field(report, "ready") is False
    assert list(field(report, "not_ready_reasons")) == [
        "comp-foo: environment differs (python: python 3.13.18 -> 3.13.20)"
        " — failed when run again here: license_scan"
    ]


def test_other_reason_is_not_rerun(tmp_path):
    verify_result = {"overall": "pass", "requirement_results": {}}
    scan_result = {"blocked": False}
    repo, call_log = setup(tmp_path / "s6", verify_result, scan_result, reason="no manifest", changes=[])

    report = provenance_tracker.check_readiness(repo, rerun_on_env_drift=True)

    assert read_calls(call_log) == []
    assert field(report, "ready") is False
    assert list(field(report, "not_ready_reasons")) == [
        "comp-foo: no provenance for current spec state (no manifest) — run hotdocs generate comp-foo"
    ]