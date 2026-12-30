# hotdocs-criterion: sha256:5045a3324bbb280226f7e47231db42df5fb089b58525b31db9660509c445d555
import json
import subprocess
from pathlib import Path

import review_packet_builder


PLAIN_REPORT = {
    "components": {
        "comp-foo": {
            "hit": True,
            "reason": None,
            "verification_report": {"overall": "pass", "mutation_score": 1.0, "criteria": []},
            "license_scan": {"component_id": "comp-foo", "evaluated": True, "blocked": False, "matches": []},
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


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def git(repo_root, *args):
    cmd = [
        "git",
        "-c", "user.name=Test",
        "-c", "user.email=test@example.com",
        "-c", "commit.gpgsign=false",
        "-c", "core.hooksPath=/dev/null",
    ] + list(args)
    result = subprocess.run(cmd, cwd=str(repo_root), capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    return result.stdout


def write_tracker_stand_in(repo_root):
    path = repo_root / "gen" / "provenance-tracker" / "provenance_tracker.py"
    path.parent.mkdir(parents=True, exist_ok=True)
    source = (
        "REPORT = " + repr(PLAIN_REPORT) + "\n"
        "\n"
        "\n"
        "def check_readiness(\n"
        "    repo_root, changed_ids=None, model=None, seed=0, llm_backend=None,\n"
        "    *, rerun_on_env_drift=False, rerun=None,\n"
        "):\n"
        "    return REPORT\n"
        "\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    )
    path.write_text(source, encoding="utf-8")


def test_ac_packet_010_generated_code_diff_never_in_packet(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    git(repo_root, "init", "-b", "main")

    write_tracker_stand_in(repo_root)

    foo_py = repo_root / "gen" / "foo" / "foo.py"
    foo_py.parent.mkdir(parents=True, exist_ok=True)
    foo_py.write_text("def foo():\n    return 1\n", encoding="utf-8")

    component_md = repo_root / "specs" / "components" / "foo" / "component.md"
    component_md.parent.mkdir(parents=True, exist_ok=True)
    component_md.write_text(
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [team-foo]\n"
        "sealed: true\n"
        "source_path: legacy/foo/\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "The foo component.\n",
        encoding="utf-8",
    )

    git(repo_root, "add", "-A")
    git(repo_root, "commit", "-m", "initial")

    git(repo_root, "checkout", "-b", "work")
    lines = []
    for n in range(1, 51):
        lines.append("MARKER_" + str(n) + " = " + str(n))
    foo_py.write_text("\n".join(lines) + "\n", encoding="utf-8")
    with component_md.open("a", encoding="utf-8") as fh:
        fh.write("One more line describing foo.\n")
    git(repo_root, "add", "-A")
    git(repo_root, "commit", "-m", "rewrite foo and touch its spec")

    packet = review_packet_builder.build_review_packet(["comp-foo"], repo_root)

    spec_diff = field(packet, "spec_diff")
    assert "specs/components/foo/component.md" in spec_diff

    dumped = json.dumps(packet, default=str)
    assert "MARKER_" not in dumped