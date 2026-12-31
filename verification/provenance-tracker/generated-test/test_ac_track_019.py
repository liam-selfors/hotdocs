# hotdocs-criterion: sha256:ea10a7bbfef1dc50c843ac7d6712109620056c08d7140de1d2927fa6b1aa58a1
import json
from pathlib import Path

import provenance_tracker


EM = "\u2014"
CHANGE = "python: python 3.13.18 -> 3.13.20"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _v(overall="pass", requirement_results=None):
    return {
        "component_id": "comp-foo",
        "criteria": [],
        "requirement_results": dict(requirement_results or {}),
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
        "overall": overall,
    }


def _l(blocked=False):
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


def _s():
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


def _miss(reason, changes):
    return {
        "hit": False,
        "reason": reason,
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
        "environment_changes": list(changes),
        "environment_error": None,
        "code_changes": [],
        "notes": [],
    }


def _make_repo(base, reason="environment differs", changes=(CHANGE,),
               verify_result=None, scan_blocked=False):
    repo_root = base / "repo"
    logs = base / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    call_log = logs / "calls.log"
    secret_log = logs / "secret.log"

    # Corpus: the one component comp-foo, not sealed.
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
        "# R-FOO-001\n\n**R-FOO-001** \u2014 foo MUST work.\n",
    )
    _write(
        repo_root / "specs" / "components" / "foo" / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: generated-test\n\nfoo works.\n",
    )

    # provenance-checker stand-in
    sealed_miss = {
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
    pc_src = (
        "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = " + repr("sha256:h") + "\n"
        "        self.spec_bundle_parts = " + repr({"spec": "sha256:s", "dependency_code": "sha256:d"}) + "\n"
        "        self.gate_versions = " + repr({"verifier": "v@1"}) + "\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "        self.indirect_code = {}\n"
        "        self.testing_hash = " + repr("sha256:e") + "\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    return None\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    return _Key()\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    return " + repr(_miss(reason, changes)) + "\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    return " + repr(sealed_miss) + "\n"
    )
    _write(repo_root / "gen" / "provenance-checker" / "provenance_checker.py", pc_src)

    # verifier-orchestrator stand-in
    if verify_result is None:
        verify_result = _v()
    vo_src = (
        "import json\n"
        "_UNSET = object()\n"
        "GATE_VERSION = " + repr("v@1") + "\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "LOG = " + repr(str(call_log)) + "\n"
        "\n"
        "def verify(component_id, repo_root, judge=_UNSET, test_author=_UNSET, *, mutate=_UNSET):\n"
        "    entry = {\n"
        "        'call': 'verify',\n"
        "        'args': [component_id, str(repo_root)],\n"
        "        'judge': judge is not _UNSET,\n"
        "        'test_author': test_author is not _UNSET,\n"
        "        'mutate': mutate is not _UNSET,\n"
        "    }\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps(entry) + '\\n')\n"
        "    return " + repr(verify_result) + "\n"
    )
    _write(repo_root / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py", vo_src)

    # license-scanner stand-in
    ls_src = (
        "import json\n"
        "LOG = " + repr(str(call_log)) + "\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return " + repr("ls@1") + "\n"
        "\n"
        "def scan(component_id, repo_root):\n"
        "    entry = {'call': 'scan', 'args': [component_id, str(repo_root)]}\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps(entry) + '\\n')\n"
        "    result = " + repr(_l(scan_blocked)) + "\n"
        "    result['component_id'] = component_id\n"
        "    return result\n"
    )
    _write(repo_root / "gen" / "license-scanner" / "license_scanner.py", ls_src)

    # secret-scanner stand-in
    ss_src = (
        "LOG = " + repr(str(secret_log)) + "\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return " + repr("ss@1") + "\n"
        "\n"
        "def scan(repo_root):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(str(repo_root) + '\\n')\n"
        "    return " + repr(_s()) + "\n"
    )
    _write(repo_root / "gen" / "secret-scanner" / "secret_scanner.py", ss_src)

    return repo_root, call_log


def _calls(call_log):
    if not call_log.exists():
        return []
    return [json.loads(line) for line in call_log.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_rerun_pass_is_ready(tmp_path):
    vr = _v("pass", {})
    repo_root, call_log = _make_repo(tmp_path / "a", verify_result=vr, scan_blocked=False)

    result = provenance_tracker.check_readiness(repo_root, rerun_on_env_drift=True)

    assert field(result, "ready") is True
    assert list(field(result, "not_ready_reasons")) == []

    calls = _calls(call_log)
    verify_calls = [c for c in calls if c["call"] == "verify"]
    scan_calls = [c for c in calls if c["call"] == "scan"]
    assert len(verify_calls) == 1
    assert verify_calls[0]["args"][0] == "comp-foo"
    assert Path(verify_calls[0]["args"][1]) == repo_root
    assert verify_calls[0]["judge"] is False
    assert verify_calls[0]["test_author"] is False
    assert verify_calls[0]["mutate"] is False
    assert len(scan_calls) == 1
    assert scan_calls[0]["args"][0] == "comp-foo"
    assert Path(scan_calls[0]["args"][1]) == repo_root
    assert [c["call"] for c in calls] == ["verify", "scan"]

    components = field(result, "components")
    entry = components["comp-foo"]
    assert field(entry, "hit") is False
    assert field(entry, "reason") == "environment differs"
    assert field(entry, "rerun") == {
        "verification_report": vr,
        "license_scan": _l(False),
    }


def test_default_does_not_rerun(tmp_path):
    repo_root, call_log = _make_repo(tmp_path / "b", verify_result=_v("pass", {}), scan_blocked=False)

    result = provenance_tracker.check_readiness(repo_root)

    assert field(result, "ready") is False
    assert _calls(call_log) == []
    assert list(field(result, "not_ready_reasons")) == [
        "comp-foo: environment differs (" + CHANGE + ") " + EM
        + " hotdocs generate comp-foo re-verifies the committed code"
    ]


def test_rerun_verification_fail_lists_failed_rids(tmp_path):
    vr = _v("fail", {"R-FOO-002": "fail", "R-FOO-001": "fail", "R-FOO-003": "pass"})
    repo_root, call_log = _make_repo(tmp_path / "c", verify_result=vr, scan_blocked=False)

    result = provenance_tracker.check_readiness(repo_root, rerun_on_env_drift=True)

    assert field(result, "ready") is False
    assert list(field(result, "not_ready_reasons")) == [
        "comp-foo: environment differs (" + CHANGE + ") " + EM
        + " failed when run again here: verification (R-FOO-001, R-FOO-002)"
    ]


def test_rerun_verification_fail_without_rids(tmp_path):
    vr = _v("fail", {})
    repo_root, call_log = _make_repo(tmp_path / "d", verify_result=vr, scan_blocked=False)

    result = provenance_tracker.check_readiness(repo_root, rerun_on_env_drift=True)

    assert field(result, "ready") is False
    entries = [r for r in field(result, "not_ready_reasons") if r.startswith("comp-foo:")]
    assert len(entries) == 1
    assert entries[0].endswith(EM + " failed when run again here: verification")


def test_rerun_license_blocked(tmp_path):
    vr = _v("pass", {})
    repo_root, call_log = _make_repo(tmp_path / "e", verify_result=vr, scan_blocked=True)

    result = provenance_tracker.check_readiness(repo_root, rerun_on_env_drift=True)

    assert field(result, "ready") is False
    assert list(field(result, "not_ready_reasons")) == [
        "comp-foo: environment differs (" + CHANGE + ") " + EM
        + " failed when run again here: license_scan"
    ]


def test_other_reason_is_not_rerun(tmp_path):
    repo_root, call_log = _make_repo(
        tmp_path / "f", reason="no manifest", changes=(), verify_result=_v("pass", {}), scan_blocked=False
    )

    result = provenance_tracker.check_readiness(repo_root, rerun_on_env_drift=True)

    assert _calls(call_log) == []
    assert list(field(result, "not_ready_reasons")) == [
        "comp-foo: no provenance for current spec state (no manifest) " + EM
        + " run hotdocs generate comp-foo"
    ]