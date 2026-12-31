# hotdocs-criterion: sha256:4f5bcc903f7bcdfa0e4927d2c9926e05631d1b36085a991ab75fc23f1ce0c5d0
import subprocess
from pathlib import Path

import review_packet_builder


CLOSING = (
    "Screenshots are local files under .hotdocs/ (not committed); "
    "attach them to the PR to show them there."
)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _git(repo_root, *args):
    subprocess.run(
        ["git", "-c", "user.name=Test User", "-c", "user.email=test@example.com"]
        + list(args),
        cwd=str(repo_root),
        check=True,
        capture_output=True,
    )


def _verification_report(component_id):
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


def _license_scan(component_id):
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


def _secret_scan():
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
        "verification_report": _verification_report(component_id),
        "license_scan": _license_scan(component_id),
        "secret_scan": _secret_scan(),
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
        "notes": [],
    }


def _report():
    return {
        "scope": "blast-radius",
        "ready": True,
        "components": {
            "comp-foo": _hit("comp-foo"),
            "comp-bar": _hit("comp-bar"),
        },
        "capabilities": {},
        "secret_scan": _secret_scan(),
        "not_ready_reasons": [],
        "notes": [],
    }


def _make_repo(repo_root, with_screenshots):
    repo_root.mkdir(parents=True, exist_ok=True)
    _git(repo_root, "init", "-b", "main")
    (repo_root / "README.md").write_text("fixture\n", encoding="utf-8")

    tracker_dir = repo_root / "gen" / "provenance-tracker"
    tracker_dir.mkdir(parents=True, exist_ok=True)
    source = (
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0,\n"
        "                    llm_backend=None, *, rerun_on_env_drift=False, rerun=None):\n"
        "    return " + repr(_report()) + "\n"
        "\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    )
    (tracker_dir / "provenance_tracker.py").write_text(source, encoding="utf-8")

    _git(repo_root, "add", "-A")
    _git(repo_root, "commit", "-m", "initial")

    if with_screenshots:
        for name in ("test_ac_foo_002", "test_ac_foo_001"):
            d = repo_root / ".hotdocs" / "screenshots" / "foo" / name
            d.mkdir(parents=True, exist_ok=True)
            (d / "final-1.png").write_bytes(b"\x89PNG\r\n\x1a\nfake-bytes")
    return repo_root


def _run_markdown(repo_root, capsys):
    capsys.readouterr()
    code = review_packet_builder.main(
        [
            "review-packet",
            "build",
            "--changed=R-FOO-001",
            "--repo-root=" + str(repo_root),
            "--format=markdown",
        ]
    )
    out = capsys.readouterr().out
    assert code == 0
    return out


def _screenshots_section(markdown):
    lines = [line.rstrip("\r") for line in markdown.splitlines()]
    starts = [i for i, line in enumerate(lines) if line.rstrip() == "## Screenshots"]
    assert len(starts) == 1, markdown
    start = starts[0]

    # The heading directly before ## Screenshots is ## Verification Results.
    previous_heading = None
    for i in range(start - 1, -1, -1):
        if lines[i].startswith("## ") or lines[i].startswith("### "):
            previous_heading = lines[i].rstrip()
            break
    assert previous_heading == "## Verification Results", markdown

    body = []
    for line in lines[start + 1:]:
        if line.startswith("## ") or line.startswith("### "):
            break
        if line.strip() == "":
            continue
        body.append(line.rstrip())
    return body


def test_screenshots_listed_per_component_and_rendered(tmp_path, capsys):
    repo_root = _make_repo(tmp_path / "repo", with_screenshots=True)

    packet = review_packet_builder.build_review_packet(["R-FOO-001"], repo_root)

    regenerated = list(field(packet, "regenerated_components"))
    assert regenerated == ["comp-foo", "comp-bar"]

    screenshots = field(packet, "screenshots")
    expected = {
        "comp-foo": [
            ".hotdocs/screenshots/foo/test_ac_foo_001/final-1.png",
            ".hotdocs/screenshots/foo/test_ac_foo_002/final-1.png",
        ],
        "comp-bar": [],
    }
    assert {k: list(v) for k, v in dict(screenshots).items()} == expected
    assert list(dict(screenshots).keys()) == regenerated

    markdown = _run_markdown(repo_root, capsys)
    body = _screenshots_section(markdown)
    assert body == [
        "- comp-foo: ![test_ac_foo_001/final-1.png]"
        "(.hotdocs/screenshots/foo/test_ac_foo_001/final-1.png)",
        "- comp-foo: ![test_ac_foo_002/final-1.png]"
        "(.hotdocs/screenshots/foo/test_ac_foo_002/final-1.png)",
        CLOSING,
    ], markdown


def test_no_screenshots_directory_renders_placeholder(tmp_path, capsys):
    repo_root = _make_repo(tmp_path / "repo", with_screenshots=False)
    assert not (repo_root / ".hotdocs" / "screenshots").exists()

    markdown = _run_markdown(repo_root, capsys)
    body = _screenshots_section(markdown)
    assert body == ["_No screenshots._", CLOSING], markdown