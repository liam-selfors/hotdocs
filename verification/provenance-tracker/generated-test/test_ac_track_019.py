# hotdocs-criterion: sha256:0d0d25ababa45de594361acc36005d383cf57f7b2e745bd8702e18e7cf9146a9
# AC-TRACK-019 (covers R-TRACK-018): a non-sealed component whose only miss
# is "environment differs" is run again with rerun_on_env_drift=True.
import copy
import json
from pathlib import Path

import provenance_tracker


CHANGE = "python: python 3.13.18 -> 3.13.20"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def full_v(overrides=None):
    v = {
        "component_id": "comp-foo",
        "criteria": [],
        "requirement_results": {},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": 1.0,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 10,
        "mutation_killed": 10,
        "mutation_survivors": [],
        "assets": [],
        "drivers": [],
        "containment": "contained by the caller",
        "overall": "pass",
    }
    if overrides:
        v.update(overrides)
    return v


def full_l(blocked):
    return {
        "component_id": "comp-foo",
        "gate_version": "ls@1",
        "evaluated": False,
        "reason": "no-reference-corpus",
        "similarity_score": None,
        "block_threshold": None,
        "blocked": blocked,
        "matches": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def full_s():
    return {
        "scope": "full",
        "gate_version": "ss@1",
        "flagged": False,
        "matches": [],
        "allowed": [],
        "digests": [],
        "unused_allowlist_entries": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build(tmp_path, reason="environment differs", verify_result=None, scan_blocked=False):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    calls_log = tmp_path / "calls.log"
    secret_log = tmp_path / "secret.log"

    write(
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
    write(
        repo_root / "specs" / "components" / "foo" / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n\n**R-FOO-001** — Foo MUST work.\n",
    )
    write(
        repo_root / "specs" / "components" / "foo" / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: llm-judge\n\nFoo works.\n",
    )

    env_changes = [CHANGE] if reason == "environment differs" else []
    miss = {
        "hit": False,
        "reason": reason,
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
        "environment_changes": env_changes,
        "environment_error": None,
        "code_changes": [],
        "notes": [],
    }
    key = {
        "spec_bundle_hash": "sha256:h",
        "spec_bundle_parts": {"spec": "sha256:s", "dependency_code": "sha256:d"},
        "gate_versions": {"verifier": "v@1"},
        "assets": [],
        "drivers": [],
        "indirect_code": {},
        "testing_hash": "sha256:e",
    }
    not_sealed = {
        "hit": False,
        "sealed": False,
        "reason": "not_sealed",
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
        "owners": None,
        "source_hash": None,
        "written_at": None,
    }
    checker_src = "\n".join([
        "import copy",
        "",
        "_MISS = " + repr(miss),
        "_KEY = " + repr(key),
        "_NOT_SEALED = " + repr(not_sealed),
        "",
        "",
        "class _Key:",
        "    def __init__(self, values):",
        "        for k, v in values.items():",
        "            setattr(self, k, v)",
        "",
        "",
        "def current_sealed_key(component_id, repo_root):",
        "    return None",
        "",
        "",
        "def current_provenance_key(component_id, repo_root):",
        "    return _Key(copy.deepcopy(_KEY))",
        "",
        "",
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):",
        "    return copy.deepcopy(_MISS)",
        "",
        "",
        "def check_sealed_provenance(component_id, repo_root):",
        "    return copy.deepcopy(_NOT_SEALED)",
        "",
    ])
    write(repo_root / "gen" / "provenance-checker" / "provenance_checker.py", checker_src)

    v = verify_result if verify_result is not None else full_v()
    verifier_src = "\n".join([
        "import copy",
        "import json",
        "",
        "_LOG = " + repr(str(calls_log)),
        "_RESULT = " + repr(v),
        "_UNSET = object()",
        "GATE_VERSION = " + repr("verifier-orchestrator@5.0.0"),
        "DEFAULT_TEST_TIMEOUT = 300.0",
        "",
        "",
        "def verify(component_id, repo_root, judge=_UNSET, test_author=_UNSET, *, mutate=_UNSET):",
        "    extra = []",
        "    if judge is not _UNSET:",
        "        extra.append('judge')",
        "    if test_author is not _UNSET:",
        "        extra.append('test_author')",
        "    if mutate is not _UNSET:",
        "        extra.append('mutate')",
        "    with open(_LOG, 'a', encoding='utf-8') as f:",
        "        f.write(json.dumps({'call': 'verify', 'args': [str(component_id), str(repo_root)], 'extra': extra}) + '\\n')",
        "    return copy.deepcopy(_RESULT)",
        "",
    ])
    write(repo_root / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py", verifier_src)

    lic = full_l(scan_blocked)
    license_src = "\n".join([
        "import copy",
        "import json",
        "",
        "_LOG = " + repr(str(calls_log)),
        "_RESULT = " + repr(lic),
        "",
        "",
        "def scan(component_id, repo_root):",
        "    with open(_LOG, 'a', encoding='utf-8') as f:",
        "        f.write(json.dumps({'call': 'scan', 'args': [str(component_id), str(repo_root)], 'extra': []}) + '\\n')",
        "    return copy.deepcopy(_RESULT)",
        "",
        "",
        "def gate_version(repo_root):",
        "    return " + repr("ls@1"),
        "",
    ])
    write(repo_root / "gen" / "license-scanner" / "license_scanner.py", license_src)

    secret_src = "\n".join([
        "import copy",
        "",
        "_LOG = " + repr(str(secret_log)),
        "_RESULT = " + repr(full_s()),
        "",
        "",
        "def scan(repo_root):",
        "    with open(_LOG, 'a', encoding='utf-8') as f:",
        "        f.write(str(repo_root) + '\\n')",
        "    return copy.deepcopy(_RESULT)",
        "",
        "",
        "def gate_version(repo_root):",
        "    return " + repr("ss@1"),
        "",
    ])
    write(repo_root / "gen" / "secret-scanner" / "secret_scanner.py", secret_src)

    return repo_root, calls_log, v, lic


def read_calls(calls_log):
    if not calls_log.exists():
        return []
    return [json.loads(line) for line in calls_log.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_rerun_passing_is_ready(tmp_path):
    repo_root, calls_log, v, lic = build(
        tmp_path, verify_result=full_v({"overall": "pass", "requirement_results": {}}), scan_blocked=False
    )
    report = provenance_tracker.check_readiness(repo_root, rerun_on_env_drift=True)

    assert field(report, "ready") is True
    assert list(field(report, "not_ready_reasons")) == []

    calls = read_calls(calls_log)
    verify_calls = [c for c in calls if c["call"] == "verify"]
    scan_calls = [c for c in calls if c["call"] == "scan"]
    assert len(verify_calls) == 1
    assert verify_calls[0]["args"] == ["comp-foo", str(repo_root)]
    assert verify_calls[0]["extra"] == []
    assert len(scan_calls) == 1
    assert scan_calls[0]["args"] == ["comp-foo", str(repo_root)]
    assert [c["call"] for c in calls] == ["verify", "scan"]

    entry = field(report, "components")["comp-foo"]
    assert field(entry, "hit") is False
    assert field(entry, "reason") == "environment differs"
    rerun = field(entry, "rerun")
    assert field(rerun, "verification_report") == v
    assert field(rerun, "license_scan") == lic
    assert dict(rerun) == {"verification_report": v, "license_scan": lic}


def test_without_flag_no_rerun(tmp_path):
    repo_root, calls_log, _v, _lic = build(tmp_path)
    report = provenance_tracker.check_readiness(repo_root)

    assert field(report, "ready") is False
    assert read_calls(calls_log) == []
    assert list(field(report, "not_ready_reasons")) == [
        "comp-foo: environment differs (" + CHANGE + ") — hotdocs generate comp-foo re-verifies the committed code"
    ]


def test_rerun_verification_fails_with_rids(tmp_path):
    repo_root, _calls_log, _v, _lic = build(
        tmp_path,
        verify_result=full_v({
            "overall": "fail",
            "requirement_results": {"R-FOO-002": "fail", "R-FOO-001": "fail", "R-FOO-003": "pass"},
        }),
    )
    report = provenance_tracker.check_readiness(repo_root, rerun_on_env_drift=True)

    assert field(report, "ready") is False
    assert list(field(report, "not_ready_reasons")) == [
        "comp-foo: environment differs (" + CHANGE + ") — failed when run again here: verification (R-FOO-001, R-FOO-002)"
    ]


def test_rerun_verification_fails_without_rids(tmp_path):
    repo_root, _calls_log, _v, _lic = build(
        tmp_path, verify_result=full_v({"overall": "fail", "requirement_results": {}})
    )
    report = provenance_tracker.check_readiness(repo_root, rerun_on_env_drift=True)

    entries = [r for r in field(report, "not_ready_reasons") if r.startswith("comp-foo:")]
    assert len(entries) == 1
    assert entries[0].endswith("— failed when run again here: verification")


def test_rerun_license_blocked(tmp_path):
    repo_root, _calls_log, _v, _lic = build(
        tmp_path, verify_result=full_v({"overall": "pass"}), scan_blocked=True
    )
    report = provenance_tracker.check_readiness(repo_root, rerun_on_env_drift=True)

    assert field(report, "ready") is False
    assert list(field(report, "not_ready_reasons")) == [
        "comp-foo: environment differs (" + CHANGE + ") — failed when run again here: license_scan"
    ]


def test_other_reason_not_rerun(tmp_path):
    repo_root, calls_log, _v, _lic = build(tmp_path, reason="no manifest")
    report = provenance_tracker.check_readiness(repo_root, rerun_on_env_drift=True)

    assert read_calls(calls_log) == []
    assert list(field(report, "not_ready_reasons")) == [
        "comp-foo: no provenance for current spec state (no manifest) — run hotdocs generate comp-foo"
    ]