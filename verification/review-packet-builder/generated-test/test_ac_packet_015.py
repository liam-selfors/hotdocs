# hotdocs-criterion: sha256:1cca4158b9d85bcadb1e178b654fdcc6ea2f550c95e614acb3ef207b743cf2b6
import shutil
import subprocess
from pathlib import Path

import review_packet_builder


CLOSING_LINE = (
    "Screenshots are local files under .hotdocs/ (not committed); "
    "attach them to the PR to show them there."
)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _plain_component(component_id):
    return {
        "hit": True,
        "reason": None,
        "verification_report": {"overall": "pass", "mutation_score": 1.0, "criteria": []},
        "license_scan": {
            "component_id": component_id,
            "evaluated": True,
            "blocked": False,
            "matches": [],
        },
        "secret_scan": None,
    }


def _report():
    return {
        "components": {
            "comp-foo": _plain_component("comp-foo"),
            "comp-bar": _plain_component("comp-bar"),
        },
        "scope": "blast-radius",
        "ready": True,
        "capabilities": {},
        "secret_scan": {"scope": "full", "flagged": False, "matches": []},
        "not_ready_reasons": [],
        "notes": [],
    }


def _git(repo_root, *args):
    subprocess.run(
        ["git", "-c", "user.name=Test", "-c", "user.email=test@example.com"] + list(args),
        cwd=str(repo_root),
        check=True,
        capture_output=True,
    )


def _write_stand_in(repo_root):
    base = repo_root / "gen" / "provenance-tracker"
    base.mkdir(parents=True, exist_ok=True)
    source = (
        "REPORT = " + repr(_report()) + "\n"
        "\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None,\n"
        "                    *, rerun_on_env_drift=False, rerun=None):\n"
        "    import copy\n"
        "    return copy.deepcopy(REPORT)\n"
        "\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    )
    (base / "provenance_tracker.py").write_text(source, encoding="utf-8")


def _build_repo(repo_root):
    repo_root.mkdir(parents=True, exist_ok=True)
    _git(repo_root, "init", "-b", "main")
    (repo_root / "README.md").write_text("fixture\n", encoding="utf-8")
    _write_stand_in(repo_root)
    _git(repo_root, "add", "-A")
    _git(repo_root, "commit", "-m", "initial")
    shots = repo_root / ".hotdocs" / "screenshots" / "foo"
    for name in ("test_ac_foo_002", "test_ac_foo_001"):
        d = shots / name
        d.mkdir(parents=True, exist_ok=True)
        (d / "final-1.png").write_bytes(b"\x89PNG not really an image")


def _run_markdown(repo_root, capsys):
    capsys.readouterr()
    code = review_packet_builder.main(
        ["review-packet", "build", "--changed=R-FOO-001", "--repo-root=" + str(repo_root)]
    )
    out = capsys.readouterr().out
    assert code == 0, out
    return out


def _screenshots_section(out):
    lines = out.splitlines()
    starts = [i for i, line in enumerate(lines) if line.strip() == "## Screenshots"]
    assert len(starts) == 1, out
    idx = starts[0]
    previous = None
    for j in range(idx - 1, -1, -1):
        if lines[j].startswith("## "):
            previous = lines[j].strip()
            break
    end = len(lines)
    for k in range(idx + 1, len(lines)):
        if lines[k].startswith("## ") or lines[k].startswith("### "):
            end = k
            break
    body = [line.rstrip() for line in lines[idx + 1:end] if line.strip() != ""]
    return previous, body


def test_ac_packet_015(tmp_path, capsys):
    repo_root = tmp_path / "repo"
    _build_repo(repo_root)

    packet = review_packet_builder.build_review_packet(["R-FOO-001"], repo_root)
    screenshots = field(packet, "screenshots")
    regenerated = list(field(packet, "regenerated_components"))
    assert regenerated == ["comp-foo", "comp-bar"]
    assert dict(screenshots) == {
        "comp-foo": [
            ".hotdocs/screenshots/foo/test_ac_foo_001/final-1.png",
            ".hotdocs/screenshots/foo/test_ac_foo_002/final-1.png",
        ],
        "comp-bar": [],
    }
    assert list(screenshots.keys()) == regenerated
    assert list(screenshots["comp-foo"]) == [
        ".hotdocs/screenshots/foo/test_ac_foo_001/final-1.png",
        ".hotdocs/screenshots/foo/test_ac_foo_002/final-1.png",
    ]

    out = _run_markdown(repo_root, capsys)
    previous, body = _screenshots_section(out)
    assert previous == "## Verification Results", out
    assert body == [
        "- comp-foo: ![test_ac_foo_001/final-1.png](.hotdocs/screenshots/foo/test_ac_foo_001/final-1.png)",
        "- comp-foo: ![test_ac_foo_002/final-1.png](.hotdocs/screenshots/foo/test_ac_foo_002/final-1.png)",
        CLOSING_LINE,
    ], out

    shutil.rmtree(str(repo_root / ".hotdocs" / "screenshots"))
    assert not (repo_root / ".hotdocs" / "screenshots").exists()

    out = _run_markdown(repo_root, capsys)
    previous, body = _screenshots_section(out)
    assert previous == "## Verification Results", out
    assert body == ["_No screenshots._", CLOSING_LINE], out