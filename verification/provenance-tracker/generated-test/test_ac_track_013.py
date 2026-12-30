# hotdocs-criterion: sha256:9124182709d2ad84033e8f08d2690adcd19e0b3e32dfda3a7ff6859bd232af85
import json
from pathlib import Path

import provenance_tracker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


SEALED_HIT = {
    "hit": True,
    "sealed": True,
    "reason": None,
    "verification_report": {"overall": "pass"},
    "license_scan": None,
    "secret_scan": None,
    "owners": ["pipeline-team"],
    "source_hash": "sha256:k",
    "written_at": "2026-11-02T00:00:00Z",
}

SEALED_MISS = {
    "hit": False,
    "sealed": True,
    "reason": "source_changed",
    "verification_report": None,
    "license_scan": None,
    "secret_scan": None,
    "owners": None,
    "source_hash": None,
    "written_at": None,
}

CLEAN_SCAN = {"flagged": False, "matches": []}

FLAGGED_SCAN = {
    "flagged": True,
    "matches": [
        {"file": "a/b.py", "line": 3, "rule_id": "AWS Access Key", "risk_tier": "high"}
    ],
}


def _v(component_id):
    return {
        "component_id": component_id,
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


def _l(component_id):
    return {
        "component_id": component_id,
        "gate_version": "ls@1",
        "evaluated": False,
        "reason": "no-reference-corpus",
        "similarity_score": None,
        "block_threshold": None,
        "blocked": False,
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


def _hit(component_id):
    return {
        "hit": True,
        "reason": None,
        "verification_report": _v(component_id),
        "license_scan": _l(component_id),
        "secret_scan": _s(),
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
        "notes": [],
    }


CHECKER_BODY = (
    "import copy\n"
    "import json\n"
    "\n"
    "class _Obj:\n"
    "    def __init__(self, **kw):\n"
    "        self.__dict__.update(kw)\n"
    "\n"
    "def _log(name, *args):\n"
    "    with open(LOG, 'a', encoding='utf-8') as f:\n"
    "        f.write(json.dumps({'name': name, 'args': list(args)}, default=str) + '\\n')\n"
    "\n"
    "def current_sealed_key(component_id, repo_root):\n"
    "    _log('current_sealed_key', component_id, repo_root)\n"
    "    if component_id in SEALED:\n"
    "        slug = component_id[len('comp-'):]\n"
    "        return _Obj(owners=['pipeline-team'], source_path='pipeline/' + slug + '/',\n"
    "                    source_hash='sha256:k', verifier_version='verifier-orchestrator@2.0.0')\n"
    "    return None\n"
    "\n"
    "def check_sealed_provenance(component_id, repo_root):\n"
    "    _log('check_sealed_provenance', component_id, repo_root)\n"
    "    return copy.deepcopy(SEALED_RESULT)\n"
    "\n"
    "def current_provenance_key(component_id, repo_root):\n"
    "    _log('current_provenance_key', component_id, repo_root)\n"
    "    return _Obj(spec_bundle_hash='sha256:h',\n"
    "                spec_bundle_parts={'spec': 'sha256:s', 'dependency_code': 'sha256:d'},\n"
    "                gate_versions={'verifier': 'v@1'}, assets=[], drivers=[],\n"
    "                indirect_code={}, testing_hash='sha256:e')\n"
    "\n"
    "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
    "    _log('check_provenance', component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts)\n"
    "    return copy.deepcopy(HITS[component_id])\n"
)

SCANNER_BODY = (
    "import copy\n"
    "\n"
    "def scan(repo_root):\n"
    "    with open(LOG, 'a', encoding='utf-8') as f:\n"
    "        f.write(str(repo_root) + '\\n')\n"
    "    return copy.deepcopy(RESULT)\n"
)


def _component_md(slug, sealed):
    text = (
        "---\n"
        "id: comp-" + slug + "\n"
        "title: " + slug.capitalize() + " Component\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
    )
    if sealed:
        text += "sealed: true\nsource_path: legacy/" + slug + "/\n"
    text += "---\n\n# " + slug.capitalize() + "\n\nA fixture component.\n"
    return text


def _build(tmp_path, sealed_result, scan_result):
    repo_root = tmp_path / "repo"
    logs = tmp_path / "logs"
    logs.mkdir()
    invocation_log = logs / "invocations.jsonl"
    scan_log = logs / "scan.log"
    gate_log = logs / "gate_runner.log"

    for slug, sealed in (("seal", True), ("plain", False)):
        d = repo_root / "specs" / "components" / slug
        d.mkdir(parents=True)
        (d / "component.md").write_text(_component_md(slug, sealed), encoding="utf-8")
    (repo_root / "legacy" / "seal").mkdir(parents=True)

    checker_dir = repo_root / "gen" / "provenance-checker"
    checker_dir.mkdir(parents=True)
    (checker_dir / "provenance_checker.py").write_text(
        "LOG = " + repr(str(invocation_log)) + "\n"
        + "SEALED = " + repr(["comp-seal"]) + "\n"
        + "SEALED_RESULT = " + repr(sealed_result) + "\n"
        + "HITS = " + repr({"comp-plain": _hit("comp-plain")}) + "\n"
        + CHECKER_BODY,
        encoding="utf-8",
    )

    scanner_dir = repo_root / "gen" / "secret-scanner"
    scanner_dir.mkdir(parents=True)
    (scanner_dir / "secret_scanner.py").write_text(
        "LOG = " + repr(str(scan_log)) + "\n"
        + "RESULT = " + repr(scan_result) + "\n"
        + SCANNER_BODY,
        encoding="utf-8",
    )

    runner_dir = repo_root / "gen" / "component-gate-runner"
    runner_dir.mkdir(parents=True)
    (runner_dir / "component_gate_runner.py").write_text(
        "with open(" + repr(str(gate_log)) + ", 'a', encoding='utf-8') as _f:\n"
        "    _f.write('loaded\\n')\n",
        encoding="utf-8",
    )

    return repo_root, invocation_log, gate_log


def _calls(invocation_log):
    if not invocation_log.exists():
        return []
    out = []
    for line in invocation_log.read_text(encoding="utf-8").splitlines():
        if line.strip():
            out.append(json.loads(line))
    return out


def _ids_for(calls, name):
    return sorted({c["args"][0] for c in calls if c["name"] == name})


def test_sealed_component_uses_sealed_check_only(tmp_path):
    repo_root, invocation_log, gate_log = _build(tmp_path, SEALED_HIT, CLEAN_SCAN)

    report = provenance_tracker.check_readiness(repo_root)

    assert field(report, "ready") is True, field(report, "not_ready_reasons")
    calls = _calls(invocation_log)
    assert _ids_for(calls, "check_sealed_provenance") == ["comp-seal"]
    assert _ids_for(calls, "check_provenance") == ["comp-plain"]
    assert _ids_for(calls, "current_provenance_key") == ["comp-plain"]
    components = field(report, "components")
    assert components["comp-seal"] == SEALED_HIT
    assert not gate_log.exists()


def test_sealed_miss_reports_sealed_reason(tmp_path):
    repo_root, invocation_log, gate_log = _build(tmp_path, SEALED_MISS, CLEAN_SCAN)

    report = provenance_tracker.check_readiness(repo_root)

    assert field(report, "ready") is False
    reasons = list(field(report, "not_ready_reasons"))
    seal_reasons = [r for r in reasons if "comp-seal" in r]
    assert seal_reasons == [
        "comp-seal: sealed provenance source_changed \u2014 run hotdocs generate comp-seal"
    ]
    assert not gate_log.exists()


def test_sealed_readiness_ignores_secret_scan(tmp_path):
    repo_root, invocation_log, gate_log = _build(tmp_path, SEALED_HIT, FLAGGED_SCAN)

    report = provenance_tracker.check_readiness(repo_root)

    reasons = list(field(report, "not_ready_reasons"))
    assert not [r for r in reasons if "comp-seal" in r], reasons
    assert field(report, "components")["comp-seal"] == SEALED_HIT
    assert not gate_log.exists()