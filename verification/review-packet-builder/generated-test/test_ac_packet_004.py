# hotdocs-criterion: sha256:1052e988b224ee8636890afe0f1dc28904c868ebca36c2c37df4a10cc519058d
import subprocess
from pathlib import Path

import review_packet_builder


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def lookup(mapping, key):
    if isinstance(mapping, dict):
        return mapping[key]
    return getattr(mapping, key)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _git(repo_root, *args):
    subprocess.run(
        ["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
         "-c", "init.defaultBranch=main", "-c", "commit.gpgsign=false"] + list(args),
        cwd=str(repo_root),
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )


def _verification_report():
    return {
        "component_id": "comp-foo",
        "criteria": [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"},
            {"id": "AC-FOO-002", "covers": "R-FOO-002", "kind": "compiled", "result": "fail",
             "failure_detail": {"message": "result.foo equals 5 failed", "expected": 5, "actual": 3},
             "failure_origin": "implementation"},
        ],
        "requirement_results": {"R-FOO-001": "pass", "R-FOO-002": "fail"},
        "interface_drift": False,
        "mutation_score": None,
        "mutation_error": None,
        "mutation_threshold": None,
        "mutation_mutants": None,
        "mutation_killed": None,
        "mutation_survivors": [],
        "assets": [],
        "drivers": [],
        "overall": "fail",
    }


def _secret_scan_result():
    return {
        "scope": "full",
        "gate_version": "secret_scanner@4.0.0+detect-secrets.1.5.0",
        "flagged": False,
        "matches": [],
        "allowed": [],
        "digests": [],
        "unused_allowlist_entries": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def _verify_report():
    return {
        "scope": "blast-radius",
        "ready": False,
        "components": {
            "comp-foo": {
                "hit": True,
                "reason": None,
                "verification_report": _verification_report(),
                "license_scan": {"blocked": False, "findings": [], "cache_hit": False},
                "secret_scan": _secret_scan_result(),
                "environment_changes": [],
            }
        },
        "capabilities": {},
        "secret_scan": _secret_scan_result(),
        "not_ready_reasons": ["comp-foo: verification overall=fail"],
    }


def _build_repo(repo_root, log_path):
    comp = repo_root / "specs" / "components" / "foo"
    _write(
        comp / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [test-team]\n"
        "depends_on: []\n"
        "sealed: true\n"
        "source_path: legacy/foo/\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A fixture component.\n",
    )
    _write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    for n in ("001", "002"):
        rid = "R-FOO-" + n
        acid = "AC-FOO-" + n
        _write(
            comp / "requirements" / (rid + ".md"),
            "# " + rid + "\n\n**" + rid + "** — Foo MUST do thing " + n + ".\n",
        )
        _write(
            comp / "acceptance" / (acid + ".md"),
            "# " + acid + "\n\n"
            "Covers: " + rid + "\n"
            "Kind: compiled\n\n"
            "```gherkin\n"
            "Given foo\n"
            "When foo runs\n"
            "Then thing " + n + " happens\n"
            "```\n",
        )
    _write(repo_root / "legacy" / "foo" / "foo.py", "VALUE = 1\n")

    stand_in = (
        "from pathlib import Path\n"
        "\n"
        "LOG_PATH = " + repr(str(log_path)) + "\n"
        "REPORT = " + repr(_verify_report()) + "\n"
        "\n"
        "\n"
        "def _log(line):\n"
        "    with open(LOG_PATH, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(line + '\\n')\n"
        "\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None,\n"
        "                    *, rerun_on_env_drift=False):\n"
        "    _log('check_readiness')\n"
        "    import copy\n"
        "    report = copy.deepcopy(REPORT)\n"
        "    report['scope'] = 'blast-radius' if changed_ids is not None else 'whole-corpus'\n"
        "    return report\n"
        "\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    _log('last_requirement_failures')\n"
        "    return []\n"
    )
    _write(repo_root / "gen" / "provenance-tracker" / "provenance_tracker.py", stand_in)

    _git(repo_root, "init")
    _git(repo_root, "add", "-A")
    _git(repo_root, "commit", "-m", "initial")

    # A spec change for the PR, committed on top.
    _write(
        comp / "requirements" / "R-FOO-002.md",
        "# R-FOO-002\n\n**R-FOO-002** — Foo MUST do thing 002 differently.\n",
    )
    _git(repo_root, "add", "-A")
    _git(repo_root, "commit", "-m", "change R-FOO-002")


def test_ac_packet_004_verification_results_are_per_criterion(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "stand_in_calls.log"
    _build_repo(repo_root, log_path)

    packet = review_packet_builder.build_review_packet(
        ["comp-foo", "R-FOO-001", "R-FOO-002"], repo_root
    )

    assert log_path.is_file(), "provenance-tracker stand-in was never called"

    verification_results = field(packet, "verification_results")
    entry = lookup(verification_results, "comp-foo")

    # Not merely an aggregate verdict.
    assert not isinstance(entry, (str, bool)), entry

    criteria = field(entry, "criteria")
    assert isinstance(criteria, list)
    by_id = {field(c, "id"): c for c in criteria}
    assert "AC-FOO-001" in by_id, criteria
    assert "AC-FOO-002" in by_id, criteria
    assert field(by_id["AC-FOO-001"], "result") == "pass"
    assert field(by_id["AC-FOO-002"], "result") == "fail"
    assert field(by_id["AC-FOO-001"], "covers") == "R-FOO-001"
    assert field(by_id["AC-FOO-002"], "covers") == "R-FOO-002"

    requirement_results = field(entry, "requirement_results")
    assert lookup(requirement_results, "R-FOO-001") == "pass"
    assert lookup(requirement_results, "R-FOO-002") == "fail"