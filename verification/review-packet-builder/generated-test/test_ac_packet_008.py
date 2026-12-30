# hotdocs-criterion: sha256:47184ea580621525dab5ea59d6c1cb3696a4befc0639afa7b78d5c85bbdc193d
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


def _report():
    return {
        "components": {
            "comp-foo": {
                "hit": True,
                "reason": None,
                "verification_report": {
                    "overall": "pass",
                    "mutation_score": 0.92,
                    "criteria": [],
                },
                "license_scan": {
                    "component_id": "comp-foo",
                    "evaluated": True,
                    "blocked": False,
                    "matches": [],
                },
                "secret_scan": None,
            },
        },
        "scope": "blast-radius",
        "ready": True,
        "capabilities": {},
        "secret_scan": {"scope": "full", "flagged": False, "matches": []},
        "not_ready_reasons": [],
        "notes": [],
    }


def _write_tracker(repo_root, log_path):
    tracker_dir = repo_root / "gen" / "provenance-tracker"
    tracker_dir.mkdir(parents=True, exist_ok=True)
    source = (
        "REPORT = " + repr(_report()) + "\n"
        "LOG_PATH = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None,\n"
        "                    *, rerun_on_env_drift=False, rerun=None):\n"
        "    with open(LOG_PATH, 'a', encoding='utf-8') as fh:\n"
        "        fh.write('check_readiness\\n')\n"
        "    return REPORT\n"
        "\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    )
    (tracker_dir / "provenance_tracker.py").write_text(source, encoding="utf-8")


def _build_repo(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _git(repo_root, "init", "-b", "main")
    (repo_root / "README.md").write_text("fixture\n", encoding="utf-8")
    log_path = tmp_path / "tracker.log"
    _write_tracker(repo_root, log_path)
    _git(repo_root, "add", "-A")
    _git(repo_root, "commit", "-m", "initial")
    return repo_root, log_path


def test_ac_packet_008_residual_risk_includes_low_mutation_score_despite_pass(tmp_path):
    repo_root, log_path = _build_repo(tmp_path)

    packet = review_packet_builder.build_review_packet(["comp-foo"], repo_root)

    assert log_path.is_file()
    assert "check_readiness" in log_path.read_text(encoding="utf-8")

    residual = field(packet, "residual_risk")
    assert isinstance(residual, list)

    foo_entries = [e for e in residual if field(e, "component_id") == "comp-foo"]
    assert len(foo_entries) == 1, residual
    message = field(foo_entries[0], "message")
    assert isinstance(message, str)
    assert "mutation_score 0.92 < 1.0 despite overall=pass" in message

    # Residual risk is its own section, distinct from pass/fail results.
    results = field(packet, "verification_results")
    assert "comp-foo" in results
    assert field(results["comp-foo"], "overall") == "pass"