# hotdocs-criterion: sha256:9fea42c54a42180bef5e0597933a15533d85e2f1bebc9d449f8d3edb59445968
import hashlib
import json
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


INTERFACE_TEXT = "# Library\n\n```\nrun() -> int\n```\n\n`run()` returns 1."
GLOSSARY_TEXT = "# Glossary\n\nNo terms."


def bundle_for(criterion_id, covers, criterion_text, requirement_text):
    return {
        "component_id": "comp-foo",
        "criterion_id": criterion_id,
        "covers": covers,
        "criterion_text": criterion_text,
        "requirement_text": requirement_text,
        "interface": INTERFACE_TEXT,
        "glossary": GLOSSARY_TEXT,
        "dependency_interfaces": {},
        "testing": "",
        "fixtures": {},
    }


def header_for(bundle):
    payload = json.dumps(
        {k: bundle[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


AC1_TEXT = (
    "# AC-FOO-001\n"
    "\n"
    "Covers: R-FOO-001\n"
    "Kind: llm-judge\n"
    "\n"
    "```gherkin\n"
    "Given the foo component's code\n"
    "When a reviewer reads it\n"
    "Then run is clearly written\n"
    "```\n"
)

AC2_TEXT = (
    "# AC-FOO-002\n"
    "\n"
    "Covers: R-FOO-002\n"
    "Kind: generated-test\n"
    "\n"
    "```gherkin\n"
    "Given the foo module\n"
    "When run is called\n"
    "Then it returns 1\n"
    "```\n"
)

R1_TEXT = "# R-FOO-001\n\n**R-FOO-001** — `run` MUST be clearly written.\n"
R2_TEXT = "# R-FOO-002\n\n**R-FOO-002** — `run()` MUST return 1.\n"


def build_fixture(repo_root):
    comp = repo_root / "specs" / "components" / "foo"
    write(
        comp / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [team-foo]\n"
        "depends_on: []\n"
        "realizes: [P-FOO]\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Returns one.\n",
    )
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(comp / "interface" / "library.md", INTERFACE_TEXT + "\n")
    write(comp / "requirements" / "R-FOO-001.md", R1_TEXT)
    write(comp / "requirements" / "R-FOO-002.md", R2_TEXT)
    write(comp / "acceptance" / "AC-FOO-001.md", AC1_TEXT)
    write(comp / "acceptance" / "AC-FOO-002.md", AC2_TEXT)
    write(
        repo_root / "specs" / "product" / "foo.md",
        "---\n"
        "id: P-FOO\n"
        "title: Foo capability\n"
        "status: draft\n"
        "owners: [team-foo]\n"
        "---\n"
        "\n"
        "# P-FOO\n"
        "\n"
        "Foo returns one.\n",
    )
    write(repo_root / "specs" / "glossary.md", GLOSSARY_TEXT + "\n")

    write(repo_root / "gen" / "foo" / "foo.py", "def run():\n    return 1\n")

    bundles = {
        "AC-FOO-001": bundle_for("AC-FOO-001", "R-FOO-001", AC1_TEXT.strip(), R1_TEXT.strip()),
        "AC-FOO-002": bundle_for("AC-FOO-002", "R-FOO-002", AC2_TEXT.strip(), R2_TEXT.strip()),
    }

    assembler_source = (
        "BUNDLES = " + repr(bundles) + "\n"
        "\n"
        "\n"
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return dict(BUNDLES[criterion_id])\n"
    )
    write(repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py", assembler_source)

    probe_source = (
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
        "    return ProbeReport()\n"
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source)

    ran = repo_root / "ran.txt"
    committed = (
        header_for(bundles["AC-FOO-002"]) + "\n"
        "from pathlib import Path\n"
        "\n"
        "\n"
        "def test_writes_ran_file():\n"
        "    Path(" + repr(str(ran)) + ").write_text('ran', encoding='utf-8')\n"
    )
    write(repo_root / "verification" / "foo" / "generated-test" / "test_ac_foo_002.py", committed)
    return ran


def test_llm_judge_runs_after_other_criteria_and_report_keeps_order(tmp_path):
    repo_root = tmp_path.resolve()
    ran = build_fixture(repo_root)
    assert not ran.exists()

    calls = []

    def judge(bundle):
        calls.append(ran.exists())
        return {"result": "pass", "rationale": "ok"}

    report = verifier_orchestrator.verify("comp-foo", repo_root, judge=judge)

    assert len(calls) == 1, "judge called " + repr(len(calls)) + " times"
    assert calls[0] is True, "ran.txt did not exist when the judge was called"

    criteria = field(report, "criteria")
    ids = [field(c, "id") for c in criteria]
    assert ids == ["AC-FOO-001", "AC-FOO-002"], repr(ids)