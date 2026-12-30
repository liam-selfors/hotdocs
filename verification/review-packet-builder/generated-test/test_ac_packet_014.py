# hotdocs-criterion: sha256:befef616212b957deb4b89c583c16454e1f9798e00363c7cf65175bd41a7e86d
import json
import subprocess
from pathlib import Path

import review_packet_builder


GIT_ID = [
    "-c", "user.name=Test Author",
    "-c", "user.email=test@example.com",
    "-c", "commit.gpgsign=false",
]

UNIQUE_SPEC_LINE = "The packet fixture line this PR added zqxv-7731."


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def git(repo, *args):
    subprocess.run(
        ["git"] + GIT_ID + list(args),
        cwd=str(repo),
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def write_tracker(repo, report):
    source = (
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0,"
        " llm_backend=None, *, rerun_on_env_drift=False, rerun=None):\n"
        "    return " + repr(report) + "\n"
        "\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    )
    write(repo / "gen" / "provenance-tracker" / "provenance_tracker.py", source)


def component_entry(overall, mutation_score, blocked):
    matches = []
    if blocked:
        matches = [{
            "reference_id": "ref-123",
            "license_family": "gpl-3.0",
            "risk_tier": "high",
            "score": 0.9,
        }]
    return {
        "hit": True,
        "reason": None,
        "verification_report": {
            "overall": overall,
            "mutation_score": mutation_score,
            "criteria": [],
        },
        "license_scan": {
            "component_id": "comp-foo",
            "evaluated": True,
            "blocked": blocked,
            "matches": matches,
        },
        "secret_scan": None,
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
        "notes": [],
    }


def sections(md):
    """Map each heading line to the lines of its section."""
    result = {}
    current = None
    for line in md.splitlines():
        if line.startswith("## ") or line.startswith("### "):
            current = line.rstrip()
            result.setdefault(current, [])
            continue
        if current is not None and line.strip():
            result[current].append(line)
    return result


def entries(lines):
    return [line for line in lines if line.startswith("- ")]


def run_main(capsys, argv):
    capsys.readouterr()
    code = review_packet_builder.main(argv)
    out = capsys.readouterr().out
    return code, out


def build_flagged_repo(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-b", "main")

    report = {
        "components": {"comp-foo": component_entry("pass", 0.92, True)},
        "scope": "blast-radius",
        "ready": False,
        "capabilities": {
            "P-FOO-CAP": {
                "hit": True,
                "reason": None,
                "capability_scenario_report": {
                    "P-FOO-CAP": {"overall": "pass", "scenarios": []},
                },
                "environment_changes": [],
            },
        },
        "secret_scan": {
            "scope": "full",
            "flagged": True,
            "matches": [{
                "rule_id": "AWS Access Key",
                "risk_tier": "high",
                "file": "a/b.py",
                "line": 3,
            }],
        },
        "not_ready_reasons": ["comp-foo: license scan blocked"],
        "notes": [],
    }
    write_tracker(repo, report)

    component_main = (
        "---\n"
        "id: comp-sealme\n"
        "title: Seal Me\n"
        "status: draft\n"
        "owners: [team-a]\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Seal Me\n"
    )
    write(repo / "specs" / "components" / "sealme" / "component.md", component_main)
    write(repo / "README.md", "fixture\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-m", "base")

    git(repo, "checkout", "-b", "work")
    component_work = (
        "---\n"
        "id: comp-sealme\n"
        "title: Seal Me\n"
        "status: draft\n"
        "owners: [team-a]\n"
        "depends_on: []\n"
        "sealed: true\n"
        "source_path: legacy/sealme/\n"
        "---\n"
        "\n"
        "# Seal Me\n"
    )
    write(repo / "specs" / "components" / "sealme" / "component.md", component_work)
    write(
        repo / "specs" / "components" / "foo" / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n\n**R-FOO-001** — " + UNIQUE_SPEC_LINE + "\n",
    )
    write(
        repo / "specs" / "components" / "foo" / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: compiled\n",
    )
    write(
        repo / "gen" / "pinme" / ".overrides.json",
        json.dumps({"overrides": [{"path": "pinme.py", "reason": "hand fix"}]}) + "\n",
    )
    git(repo, "add", "-A")
    git(repo, "commit", "-m", "work changes")
    return repo


def test_markdown_renders_real_detail_for_every_section(tmp_path, capsys):
    repo = build_flagged_repo(tmp_path)
    argv = ["review-packet", "build", "--changed=R-FOO-001", "--repo-root=" + str(repo)]

    code, md = run_main(capsys, argv)
    assert code == 0, md
    secs = sections(md)

    # License scan: the match's own detail, not a bare status word.
    assert "### License Scan" in secs, md
    lic = entries(secs["### License Scan"])
    assert lic, md
    assert any("ref-123" in line for line in lic), md

    # Secret scan: the match's own detail.
    assert "### Secret Scan" in secs, md
    sec = entries(secs["### Secret Scan"])
    assert sec, md
    assert any("a/b.py" in line for line in sec), md

    # Capability scenarios: flat entry line with the P-id.
    assert "## Capability Scenarios" in secs, md
    caps = entries(secs["## Capability Scenarios"])
    assert any(line.startswith("- P-FOO-CAP") for line in caps), md

    # Exemption changes: sealed and pinned override ids on their labeled lines.
    assert "## Exemption Changes" in secs, md
    ex_lines = secs["## Exemption Changes"]
    sealed = [l for l in ex_lines if l.startswith("**Sealed:**")]
    pinned = [l for l in ex_lines if l.startswith("**Pinned Overrides:**")]
    assert len(sealed) >= 1 and len(pinned) >= 1, md
    assert "comp-sealme" in sealed[0], md
    assert "comp-pinme" in pinned[0], md

    # Verification results: the regenerated component.
    assert "## Verification Results" in secs, md
    ver = entries(secs["## Verification Results"])
    assert any(line.startswith("- comp-foo") for line in ver), md

    # Provenance hit status.
    assert "## Provenance Hit Status" in secs, md
    hits = [l.strip() for l in entries(secs["## Provenance Hit Status"])]
    assert "- comp-foo: hit=true" in hits, md

    # Spec diff text and the changed requirement.
    assert UNIQUE_SPEC_LINE in md, md
    assert "R-FOO-001" in md, md

    # Residual risk message, as the packet itself reports it.
    code_json, out_json = run_main(capsys, argv + ["--format=json"])
    assert code_json == 0, out_json
    packet = json.loads(out_json)
    risks = field(packet, "residual_risk")
    assert len(risks) == 1, out_json
    message = field(risks[0], "message")
    assert isinstance(message, str) and message.strip()
    assert message in md, md


def test_markdown_renders_empty_placeholders_when_nothing_flagged(tmp_path, capsys):
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-b", "main")
    report = {
        "components": {"comp-foo": component_entry("pass", 1.0, False)},
        "scope": "blast-radius",
        "ready": True,
        "capabilities": {},
        "secret_scan": {"scope": "full", "flagged": False, "matches": []},
        "not_ready_reasons": [],
        "notes": [],
    }
    write_tracker(repo, report)
    write(repo / "README.md", "fixture\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-m", "base")

    code, md = run_main(
        capsys,
        ["review-packet", "build", "--changed=R-FOO-001", "--repo-root=" + str(repo)],
    )
    assert code == 0, md
    secs = sections(md)

    for heading in ("### License Scan", "### Secret Scan", "## Capability Scenarios"):
        assert heading in secs, heading + " missing:\n" + md
        lines = secs[heading]
        assert len(lines) >= 1, heading + " has no placeholder:\n" + md
        assert entries(lines) == [], heading + " has entry lines:\n" + md

    assert "## Verification Results" in secs, md
    ver = entries(secs["## Verification Results"])
    assert any(line.startswith("- comp-foo") for line in ver), md