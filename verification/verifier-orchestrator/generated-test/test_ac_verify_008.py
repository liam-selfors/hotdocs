# hotdocs-criterion: sha256:dd9b4e3c8742794aae628d333be52e904288b9cd58465da357767e2ee139f724
import json
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


FENCE = "`" * 3

CRITERION_TEXT = {
    "AC-QUX-001": (
        "Given a number 1\n"
        "When bar is called with it\n"
        "Then the result is 2\n"
    ),
    "AC-QUX-002": (
        "Given the qux interface\n"
        "When a reader reads it\n"
        "Then it is clear\n"
    ),
}

COVERS = {"AC-QUX-001": "R-QUX-001", "AC-QUX-002": "R-QUX-002"}

REQUIREMENT_TEXT = {
    "R-QUX-001": "**R-QUX-001** — `bar(x)` MUST return `x + 1`.",
    "R-QUX-002": "**R-QUX-002** — The interface MUST be clear.",
}

LIBRARY_MD = (
    "# Library\n"
    "\n"
    + FENCE + "\n"
    "bar(x)\n"
    + FENCE + "\n"
    "\n"
    "`bar(x)` returns `x + 1`.\n"
)

FIXTURE_TEST_SOURCE = (
    "import qux\n"
    "\n"
    "\n"
    "def test_bar_adds_one():\n"
    "    assert qux.bar(1) == 2\n"
)


def build_fixture(repo_root):
    comp = repo_root / "specs" / "components" / "qux"
    write(
        comp / "component.md",
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [qux-team]\n"
        "depends_on: []\n"
        "realizes: [P-QUX]\n"
        "---\n"
        "\n"
        "# Qux\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Adds one.\n",
    )
    write(
        repo_root / "specs" / "product" / "qux.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [qux-team]\n"
        "---\n"
        "\n"
        "# P-QUX\n"
        "\n"
        "Qux adds one.\n",
    )
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(comp / "interface" / "library.md", LIBRARY_MD)
    for rid, text in REQUIREMENT_TEXT.items():
        write(comp / "requirements" / (rid + ".md"), "# " + rid + "\n\n" + text + "\n")
    kinds = {"AC-QUX-001": "generated-test", "AC-QUX-002": "llm-judge"}
    for cid, kind in kinds.items():
        write(
            comp / "acceptance" / (cid + ".md"),
            "# " + cid + "\n"
            "\n"
            "Covers: " + COVERS[cid] + "\n"
            "Kind: " + kind + "\n"
            "\n"
            + FENCE + "gherkin\n"
            + CRITERION_TEXT[cid]
            + FENCE + "\n",
        )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\nNone.\n")

    write(
        repo_root / "gen" / "qux" / "qux.py",
        "def bar(x):\n"
        "    return x + 1\n",
    )

    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "COVERS = " + repr(COVERS) + "\n"
        "CRITERION_TEXT = " + repr(CRITERION_TEXT) + "\n"
        "REQUIREMENT_TEXT = " + repr(REQUIREMENT_TEXT) + "\n"
        "INTERFACE = " + repr(LIBRARY_MD) + "\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    covers = COVERS[criterion_id]\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': covers,\n"
        "        'criterion_text': CRITERION_TEXT[criterion_id],\n"
        "        'requirement_text': REQUIREMENT_TEXT[covers],\n"
        "        'interface': INTERFACE,\n"
        "        'glossary': 'None.',\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': '',\n"
        "        'fixtures': {},\n"
        "    }\n",
    )

    write(
        repo_root / "gen" / "test-probe" / "test_probe.py",
        "class ProbeReport:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    return ProbeReport()\n",
    )


def test_verify_twice_gives_identical_reports(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)

    log_dir = tmp_path / "logs"
    log_dir.mkdir()
    judge_log = log_dir / "judge.log"
    author_log = log_dir / "author.log"

    def fake_judge(bundle):
        with open(judge_log, "a", encoding="utf-8") as fh:
            fh.write("called " + str(field(bundle, "criterion_id")) + "\n")
        return {"result": "pass", "rationale": "The interface is clear."}

    def fake_author(bundle):
        with open(author_log, "a", encoding="utf-8") as fh:
            fh.write("called " + str(field(bundle, "criterion_id")) + "\n")
        cid = field(bundle, "criterion_id")
        name = "test_" + cid.lower().replace("-", "_") + ".py"
        return {
            "component_id": "comp-qux",
            "criterion_id": cid,
            "model": "fake-model",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "file": {
                "path": "verification/qux/generated-test/" + name,
                "content": FIXTURE_TEST_SOURCE,
            },
            "model_call_error": None,
            "repair_attempts": 0,
            "probe_findings": [],
        }

    first = verifier_orchestrator.verify(
        "comp-qux", repo_root, judge=fake_judge, test_author=fake_author
    )
    second = verifier_orchestrator.verify(
        "comp-qux", repo_root, judge=fake_judge, test_author=fake_author
    )

    first_dict = first.to_dict()
    second_dict = second.to_dict()

    # Guard against a vacuous comparison: both runs really verified the fixture.
    assert field(first, "component_id") == "comp-qux"
    ids = sorted(field(c, "id") for c in field(first, "criteria"))
    assert ids == ["AC-QUX-001", "AC-QUX-002"]
    assert judge_log.is_file()
    assert len(judge_log.read_text(encoding="utf-8").splitlines()) == 2

    assert first_dict == second_dict
    assert json.dumps(first_dict, sort_keys=True, default=str) == json.dumps(
        second_dict, sort_keys=True, default=str
    )
    assert field(first, "overall") == field(second, "overall")
    assert field(first, "criteria") == field(second, "criteria")
    assert field(first, "requirement_results") == field(second, "requirement_results")