# hotdocs-criterion: sha256:839146310d1de30d815802605b40b50831bc31d059c6f455da41d695edf76668
import dataclasses
import json
import subprocess
from pathlib import Path

import review_packet_builder


OLD_MARKER = "OLDGENMARKERQX"
NEW_MARKER = "NEWGENMARKERQX"
WIP_MARKER = "WIPGENMARKERQX"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def to_plain(value):
    if isinstance(value, dict):
        return {str(k): to_plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [to_plain(v) for v in value]
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return to_plain(dataclasses.asdict(value))
    if isinstance(value, Path):
        return str(value)
    if hasattr(value, "__dict__") and not isinstance(value, type):
        return to_plain(vars(value))
    return value


def git(repo, *args):
    subprocess.run(
        ["git", "-c", "user.name=Test", "-c", "user.email=test@example.com",
         "-c", "commit.gpgsign=false", *args],
        cwd=str(repo), check=True, capture_output=True, text=True,
    )


def gen_code(marker, count, variant):
    text = "# generated module\n"
    for i in range(count):
        text += "def " + marker.lower() + "_func_" + str(i) + "(x):\n"
        text += "    # " + marker + str(i) + "\n"
        text += "    return x " + variant + " " + str(i) + "  # " + marker + "_ret" + str(i) + "\n\n"
    return text


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def verification_report():
    return {
        "component_id": "comp-foo",
        "criteria": [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "generated-test", "result": "pass"},
        ],
        "requirement_results": {"R-FOO-001": "pass"},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": 1.0,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 4,
        "mutation_killed": 4,
        "mutation_survivors": [],
        "assets": [],
        "drivers": [],
        "overall": "pass",
    }


def secret_scan_result():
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


def verify_report():
    return {
        "scope": "blast-radius",
        "ready": True,
        "components": {
            "comp-foo": {
                "hit": True,
                "reason": None,
                "verification_report": verification_report(),
                "license_scan": {"blocked": False, "matches": [], "gate_version": "license_scanner@1.0.0"},
                "secret_scan": secret_scan_result(),
                "environment_changes": [],
            }
        },
        "capabilities": {},
        "secret_scan": secret_scan_result(),
        "not_ready_reasons": [],
    }


def build_repo(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    log_path = tmp_path / "tracker_calls.log"

    subprocess.run(["git", "init"], cwd=str(repo), check=True, capture_output=True)
    subprocess.run(["git", "symbolic-ref", "HEAD", "refs/heads/main"], cwd=str(repo),
                   check=True, capture_output=True)

    comp_dir = repo / "specs" / "components" / "foo"
    write(comp_dir / "component.md",
          "---\n"
          "id: comp-foo\n"
          "title: Foo\n"
          "status: draft\n"
          "owners: [team-foo]\n"
          "depends_on: []\n"
          "sealed: true\n"
          "source_path: legacy/foo/\n"
          "---\n\n"
          "# Foo\n\nThe foo component.\n")
    write(comp_dir / "requirements" / "R-FOO-001.md",
          "# R-FOO-001\n\n**R-FOO-001** \u2014 The foo MUST return its input plus one.\n")
    write(comp_dir / "acceptance" / "AC-FOO-001.md",
          "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: generated-test\n\n"
          "```gherkin\nGiven an input 1\nWhen foo runs\nThen it returns 2\n```\n")
    write(comp_dir / "constraints.md", "# Constraints\n\nNone.\n")

    write(repo / "gen" / "foo" / "foo.py", gen_code(OLD_MARKER, 40, "+"))

    tracker_src = (
        "from pathlib import Path\n\n"
        "LOG_PATH = " + repr(str(log_path)) + "\n"
        "REPORT = " + repr(verify_report()) + "\n\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None,\n"
        "                    *, rerun_on_env_drift=False, rerun=None):\n"
        "    with open(LOG_PATH, 'a') as fh:\n"
        "        fh.write('check_readiness\\n')\n"
        "    return REPORT\n\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    )
    write(repo / "gen" / "provenance-tracker" / "provenance_tracker.py", tracker_src)

    git(repo, "add", "-A")
    git(repo, "commit", "-m", "initial")

    git(repo, "checkout", "-b", "feature")
    write(comp_dir / "requirements" / "R-FOO-001.md",
          "# R-FOO-001\n\n**R-FOO-001** \u2014 The foo MUST return its input plus two.\n")
    write(repo / "gen" / "foo" / "foo.py", gen_code(NEW_MARKER, 55, "*"))
    git(repo, "add", "-A")
    git(repo, "commit", "-m", "change foo spec and regenerate")

    # An uncommitted, further substantial generated-code change.
    write(repo / "gen" / "foo" / "foo.py", gen_code(WIP_MARKER, 30, "-"))

    return repo, log_path


def assert_no_gen_diff(text):
    for marker in (OLD_MARKER, NEW_MARKER, WIP_MARKER):
        assert marker not in text, "generated-code content " + marker + " found in packet"
        assert marker.lower() not in text, "generated-code content " + marker.lower() + " found in packet"
    for header in ("a/gen/foo/foo.py", "b/gen/foo/foo.py", "diff --git a/gen/"):
        assert header not in text, "generated-code diff header " + header + " found in packet"


def test_ac_packet_010_no_generated_code_diff(tmp_path, capsys):
    repo, log_path = build_repo(tmp_path)
    changed = ["comp-foo", "R-FOO-001"]

    packet = review_packet_builder.build_review_packet(changed, repo)

    assert log_path.is_file() and "check_readiness" in log_path.read_text()

    # Sanity: the packet is a real packet.
    field(packet, "spec_diff")
    regenerated = field(packet, "regenerated_components")

    plain = to_plain(packet)
    text = json.dumps(plain, default=str) + "\n" + repr(packet)
    assert_no_gen_diff(text)

    # The rendered CLI output, in both formats, carries none either.
    for fmt in ("markdown", "json"):
        code = review_packet_builder.main([
            "review-packet", "build",
            "--changed=comp-foo", "--changed=R-FOO-001",
            "--repo-root=" + str(repo),
            "--format=" + fmt,
        ])
        out = capsys.readouterr()
        assert code == 0, out.err
        assert_no_gen_diff(out.out)

    assert regenerated is not None