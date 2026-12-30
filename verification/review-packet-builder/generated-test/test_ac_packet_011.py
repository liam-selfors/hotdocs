# hotdocs-criterion: sha256:2f9030752e8c6ebc68796be8725c7a9ab9116f79c0ce39ad8dbbb7560cd72383
import subprocess
from pathlib import Path

import review_packet_builder


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _git(repo_root, *args):
    subprocess.run(
        ["git", "-c", "user.name=Test", "-c", "user.email=test@example.com", *args],
        cwd=str(repo_root),
        check=True,
        capture_output=True,
    )


VERIFICATION_REPORT = {"overall": "pass", "mutation_score": 1.0, "criteria": []}
LICENSE_SCAN = {"component_id": "comp-foo", "evaluated": True, "blocked": False, "matches": []}
TOP_SECRET_SCAN = {
    "scope": "full",
    "flagged": True,
    "matches": [
        {"rule_id": "AWS Access Key", "risk_tier": "high", "file": "a/b.py", "line": 3}
    ],
}
CAPABILITY_REPORT = {"P-ZERO-EDIT": {"overall": "pass", "scenarios": []}}

REPORT = {
    "components": {
        "comp-foo": {
            "hit": True,
            "reason": None,
            "verification_report": VERIFICATION_REPORT,
            "license_scan": LICENSE_SCAN,
            "secret_scan": None,
            "environment_changes": [],
            "environment_error": None,
            "code_changes": [],
            "notes": [],
        },
    },
    "scope": "blast-radius",
    "ready": True,
    "capabilities": {
        "P-ZERO-EDIT": {
            "hit": True,
            "reason": None,
            "capability_scenario_report": CAPABILITY_REPORT,
            "environment_changes": [],
        },
    },
    "secret_scan": TOP_SECRET_SCAN,
    "not_ready_reasons": [],
    "notes": [],
}

FORBIDDEN = [
    "verifier-orchestrator",
    "license-scanner",
    "secret-scanner",
    "capability-scenario-verifier",
]


def _write_raising_module(repo_root, slug, log_path):
    module_name = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    src = (
        "with open(" + repr(str(log_path)) + ", 'a', encoding='utf-8') as _f:\n"
        "    _f.write(" + repr(slug + "\n") + ")\n"
        "raise RuntimeError(" + repr(slug + " must not be loaded") + ")\n"
    )
    (d / (module_name + ".py")).write_text(src, encoding="utf-8")


def _write_tracker(repo_root):
    d = repo_root / "gen" / "provenance-tracker"
    d.mkdir(parents=True, exist_ok=True)
    src = (
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, **kwargs):\n"
        "    return " + repr(REPORT) + "\n"
        "\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    )
    (d / "provenance_tracker.py").write_text(src, encoding="utf-8")


def test_ac_packet_011_fields_read_only_from_verify_report(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "forbidden_loads.log"

    _git(repo_root, "init", "-b", "main")
    (repo_root / "specs").mkdir()
    (repo_root / "specs" / "README.md").write_text("# specs\n", encoding="utf-8")

    _write_tracker(repo_root)
    for slug in FORBIDDEN:
        _write_raising_module(repo_root, slug, log_path)

    _git(repo_root, "add", "-A")
    _git(repo_root, "commit", "-m", "initial")

    packet = review_packet_builder.build_review_packet(["comp-foo"], repo_root)

    # verification_results straight from the report
    verification_results = field(packet, "verification_results")
    assert dict(verification_results) == {"comp-foo": VERIFICATION_REPORT}

    # compliance_flags from the report's license_scan and top-level secret_scan
    compliance = field(packet, "compliance_flags")
    assert list(field(compliance, "license_scan")) == []
    secret_entries = list(field(compliance, "secret_scan"))
    assert len(secret_entries) == 1
    entry = secret_entries[0]
    assert field(entry, "component_id") is None
    result = field(entry, "result")
    assert field(result, "flagged") is True
    assert list(field(result, "matches")) == TOP_SECRET_SCAN["matches"]
    assert result == TOP_SECRET_SCAN

    # provenance_hit_status from the real `hit` field
    assert dict(field(packet, "provenance_hit_status")) == {"comp-foo": True}

    # capability_scenarios from the capability's own report, unwrapped not
    assert dict(field(packet, "capability_scenarios")) == {"P-ZERO-EDIT": CAPABILITY_REPORT}

    # none of the four modules was loaded
    loaded = log_path.read_text(encoding="utf-8") if log_path.exists() else ""
    assert loaded.strip() == "", "modules loaded: " + repr(loaded.split())