# hotdocs-criterion: sha256:9db0651ed7409ec840c1e70aeddec113da09887849b314a8cfe9a129ddf99039
import subprocess
from pathlib import Path

import review_packet_builder


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _git(repo_root, *args):
    subprocess.run(
        ["git", "-c", "user.name=Test", "-c", "user.email=test@example.com"] + list(args),
        cwd=str(repo_root),
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )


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


def _flagged_s():
    s = _s()
    s["flagged"] = True
    s["matches"] = [
        {"rule_id": "AWS Access Key", "risk_tier": "high", "file": "a/b.py", "line": 3}
    ]
    return s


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


def _capability_result():
    return {
        "hit": True,
        "reason": None,
        "capability_scenario_report": {"P-ZERO-EDIT": {"overall": "pass", "scenarios": []}},
        "environment_changes": [],
    }


def _report():
    return {
        "scope": "blast-radius",
        "ready": True,
        "components": {"comp-foo": _hit("comp-foo")},
        "capabilities": {"P-ZERO-EDIT": _capability_result()},
        "secret_scan": _flagged_s(),
        "not_ready_reasons": [],
        "notes": [],
    }


FORBIDDEN = [
    ("verifier-orchestrator", "verifier_orchestrator"),
    ("license-scanner", "license_scanner"),
    ("secret-scanner", "secret_scanner"),
    ("capability-scenario-verifier", "capability_scenario_verifier"),
]


def _write_stand_in(repo_root, report):
    d = repo_root / "gen" / "provenance-tracker"
    d.mkdir(parents=True, exist_ok=True)
    src = (
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None,\n"
        "                    *, rerun_on_env_drift=False, rerun=None):\n"
        "    return " + repr(report) + "\n"
        "\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    )
    (d / "provenance_tracker.py").write_text(src, encoding="utf-8")


def _write_forbidden(repo_root, log_path):
    for slug, module_name in FORBIDDEN:
        d = repo_root / "gen" / slug
        d.mkdir(parents=True, exist_ok=True)
        src = (
            "with open(" + repr(str(log_path)) + ", 'a', encoding='utf-8') as _f:\n"
            "    _f.write(" + repr(slug + "\n") + ")\n"
            "raise RuntimeError(" + repr(slug + " must not be loaded") + ")\n"
        )
        (d / (module_name + ".py")).write_text(src, encoding="utf-8")


def test_ac_packet_011_fields_read_from_verify_report_only(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "forbidden_loads.log"

    _git(repo_root, "init", "-b", "main")
    (repo_root / "README.md").write_text("fixture\n", encoding="utf-8")

    report = _report()
    _write_stand_in(repo_root, report)
    _write_forbidden(repo_root, log_path)

    _git(repo_root, "add", "-A")
    _git(repo_root, "commit", "-m", "initial")

    packet = review_packet_builder.build_review_packet(["comp-foo"], repo_root)

    # verification_results come from the VerifyReport's components map
    verification_results = field(packet, "verification_results")
    assert dict(verification_results) == {"comp-foo": _v("comp-foo")}

    # compliance_flags come from the components' license_scan and the top-level secret_scan
    compliance_flags = field(packet, "compliance_flags")
    license_flags = list(field(compliance_flags, "license_scan"))
    assert license_flags == []

    secret_flags = list(field(compliance_flags, "secret_scan"))
    assert len(secret_flags) == 1
    entry = secret_flags[0]
    assert field(entry, "component_id") is None
    assert field(entry, "result") == _flagged_s()

    # provenance_hit_status is each component's `hit`
    hit_status = field(packet, "provenance_hit_status")
    assert dict(hit_status) == {"comp-foo": True}

    # capability_scenarios is each capability's capability_scenario_report, as read
    capability_scenarios = field(packet, "capability_scenarios")
    assert dict(capability_scenarios) == {
        "P-ZERO-EDIT": {"P-ZERO-EDIT": {"overall": "pass", "scenarios": []}}
    }

    # none of the four upstream modules was ever loaded
    loaded = log_path.read_text(encoding="utf-8").splitlines() if log_path.exists() else []
    assert loaded == []