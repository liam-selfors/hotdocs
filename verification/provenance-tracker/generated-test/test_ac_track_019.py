# hotdocs-criterion: sha256:ee077da7cfbe7ae42bbc0e1bd1356c8ede93d663c29c995030461d4e52bf5790
import json
from pathlib import Path

import provenance_tracker


DASH = "\u2014"
CHANGES = ["python: python 3.13.18 -> 3.13.20"]


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def plain(value):
    if value is None or isinstance(value, (dict, list, str, int, float, bool)):
        return value
    if callable(getattr(value, "to_dict", None)):
        return value.to_dict()
    return value


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_repo(tmp_path, reason, environment_changes, verify_result, scan_result):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    call_log = tmp_path / "calls.log"
    secret_log = tmp_path / "secret.log"

    write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "---\n"
        "\n"
        "# Foo\n",
    )

    zero = "sha256:" + "0" * 64
    checker_src = (
        "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = " + repr(zero) + "\n"
        "        self.spec_bundle_parts = " + repr({"spec": zero, "dependency_code": zero}) + "\n"
        "        self.gate_versions = " + repr({
            "compiler": "criterion-compiler@1.0.0",
            "generated_test": "generated_test@1.0.0",
            "verifier": "verifier-orchestrator@5.0.0",
            "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
            "secret_scanner": "secret_scanner@0.0.0",
            "generator": "generator@3.0.0+v11",
        }) + "\n"
        "        self.assets = " + repr([{
            "kind": "python", "path": ".", "definition_sha256": None,
            "adapter_sha256": zero, "versions": {"python": "3.13.20"},
            "lockfile_sha256": None,
        }]) + "\n"
        "        self.drivers = []\n"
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
        "        'hit': False,\n"
        "        'reason': " + repr(reason) + ",\n"
        "        'verification_report': None,\n"
        "        'license_scan': None,\n"
        "        'secret_scan': None,\n"
        "        'environment_changes': " + repr(list(environment_changes)) + ",\n"
        "    }\n"
        "\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    return {\n"
        "        'hit': False, 'sealed': False, 'reason': 'not_sealed',\n"
        "        'verification_report': None, 'license_scan': None, 'secret_scan': None,\n"
        "        'owners': None, 'source_hash': None, 'written_at': None,\n"
        "    }\n"
    )
    write(repo_root / "gen" / "provenance-checker" / "provenance_checker.py", checker_src)

    verifier_src = (
        "import json\n"
        "\n"
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    with open(" + repr(str(call_log)) + ", 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps(['verify', component_id, str(repo_root),\n"
        "                             judge is None, test_author is None]) + '\\n')\n"
        "    return " + repr(verify_result) + "\n"
    )
    write(repo_root / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py", verifier_src)

    license_src = (
        "import json\n"
        "\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'license_scanner@4.0.0-no-reference-corpus'\n"
        "\n"
        "\n"
        "def scan(component_id, repo_root):\n"
        "    with open(" + repr(str(call_log)) + ", 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps(['scan', component_id, str(repo_root)]) + '\\n')\n"
        "    return " + repr(scan_result) + "\n"
    )
    write(repo_root / "gen" / "license-scanner" / "license_scanner.py", license_src)

    secret_src = (
        "def gate_version(repo_root):\n"
        "    return 'secret_scanner@0.0.0'\n"
        "\n"
        "\n"
        "def scan(repo_root):\n"
        "    with open(" + repr(str(secret_log)) + ", 'a', encoding='utf-8') as fh:\n"
        "        fh.write(str(repo_root) + '\\n')\n"
        "    return {'flagged': False, 'matches': []}\n"
    )
    write(repo_root / "gen" / "secret-scanner" / "secret_scanner.py", secret_src)

    return repo_root, call_log


def read_calls(call_log):
    if not call_log.exists():
        return []
    return [json.loads(line) for line in call_log.read_text(encoding="utf-8").splitlines() if line.strip()]


PASS_REPORT = {"overall": "pass", "requirement_results": {}}
ENV_PREFIX = "comp-foo: environment differs (python: python 3.13.18 -> 3.13.20) " + DASH + " "


def test_rerun_passes_makes_component_ready(tmp_path):
    repo_root, call_log = build_repo(
        tmp_path, "environment differs", CHANGES, PASS_REPORT, {"blocked": False}
    )
    result = provenance_tracker.check_readiness(repo_root, rerun_on_env_drift=True)

    assert field(result, "ready") is True
    assert list(field(result, "not_ready_reasons")) == []

    calls = read_calls(call_log)
    assert calls == [
        ["verify", "comp-foo", str(repo_root), True, True],
        ["scan", "comp-foo", str(repo_root)],
    ]

    entry = field(result, "components")["comp-foo"]
    assert field(entry, "hit") is False
    assert field(entry, "reason") == "environment differs"
    rerun = field(entry, "rerun")
    assert plain(field(rerun, "verification_report")) == {"overall": "pass", "requirement_results": {}}
    assert plain(field(rerun, "license_scan")) == {"blocked": False}


def test_without_flag_no_rerun(tmp_path):
    repo_root, call_log = build_repo(
        tmp_path, "environment differs", CHANGES, PASS_REPORT, {"blocked": False}
    )
    result = provenance_tracker.check_readiness(repo_root)

    assert field(result, "ready") is False
    assert read_calls(call_log) == []
    assert list(field(result, "not_ready_reasons")) == [
        ENV_PREFIX + "hotdocs generate comp-foo re-verifies the committed code"
    ]


def test_rerun_verification_fails_with_rids(tmp_path):
    report = {
        "overall": "fail",
        "requirement_results": {"R-FOO-002": "fail", "R-FOO-001": "fail", "R-FOO-003": "pass"},
    }
    repo_root, call_log = build_repo(
        tmp_path, "environment differs", CHANGES, report, {"blocked": False}
    )
    result = provenance_tracker.check_readiness(repo_root, rerun_on_env_drift=True)

    assert field(result, "ready") is False
    assert list(field(result, "not_ready_reasons")) == [
        ENV_PREFIX + "failed when run again here: verification (R-FOO-001, R-FOO-002)"
    ]


def test_rerun_verification_fails_without_rids(tmp_path):
    report = {"overall": "fail", "requirement_results": {}}
    repo_root, call_log = build_repo(
        tmp_path, "environment differs", CHANGES, report, {"blocked": False}
    )
    result = provenance_tracker.check_readiness(repo_root, rerun_on_env_drift=True)

    assert field(result, "ready") is False
    reasons = list(field(result, "not_ready_reasons"))
    assert len(reasons) == 1
    assert reasons[0].endswith(DASH + " failed when run again here: verification")


def test_rerun_license_scan_blocked(tmp_path):
    repo_root, call_log = build_repo(
        tmp_path, "environment differs", CHANGES, PASS_REPORT, {"blocked": True}
    )
    result = provenance_tracker.check_readiness(repo_root, rerun_on_env_drift=True)

    assert field(result, "ready") is False
    assert list(field(result, "not_ready_reasons")) == [
        ENV_PREFIX + "failed when run again here: license_scan"
    ]


def test_other_reason_is_not_rerun(tmp_path):
    repo_root, call_log = build_repo(
        tmp_path, "no manifest", [], PASS_REPORT, {"blocked": False}
    )
    result = provenance_tracker.check_readiness(repo_root, rerun_on_env_drift=True)

    assert read_calls(call_log) == []
    assert list(field(result, "not_ready_reasons")) == [
        "comp-foo: no provenance for current spec state (no manifest) " + DASH + " run hotdocs generate comp-foo"
    ]