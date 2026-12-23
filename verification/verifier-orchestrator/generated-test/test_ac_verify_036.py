# hotdocs-criterion: sha256:1be720f66503cbee668611b2d3e8f0b80b70591629745ea3e076ec48919ca359
import hashlib
import json
from pathlib import Path

import verifier_orchestrator


CRITERION_TEXT = "Given foo When run Then it returns 1"
REQUIREMENT_TEXT = "R-FOO-002 run() returns 1."
INTERFACE_TEXT = "# Library\n\n```\nrun()\n```"
GLOSSARY_TEXT = "# Glossary"
TESTING_TEXT = ""


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def header_for_bundle():
    bundle = {
        "criterion_text": CRITERION_TEXT,
        "requirement_text": REQUIREMENT_TEXT,
        "interface": INTERFACE_TEXT,
        "glossary": GLOSSARY_TEXT,
        "testing": TESTING_TEXT,
    }
    payload = json.dumps(
        {k: bundle[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def assembler_source():
    return (
        "COVERS = {'AC-FOO-001': 'R-FOO-001', 'AC-FOO-002': 'R-FOO-002'}\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': COVERS.get(criterion_id, 'R-FOO-001'),\n"
        "        'criterion_text': " + repr(CRITERION_TEXT) + ",\n"
        "        'requirement_text': " + repr(REQUIREMENT_TEXT) + ",\n"
        "        'interface': " + repr(INTERFACE_TEXT) + ",\n"
        "        'glossary': " + repr(GLOSSARY_TEXT) + ",\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': " + repr(TESTING_TEXT) + ",\n"
        "        'fixtures': {},\n"
        "    }\n"
    )


def probe_source():
    return (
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


def acceptance(cid, covers, kind):
    return (
        "# " + cid + "\n"
        "\n"
        "Covers: " + covers + "\n"
        "Kind: " + kind + "\n"
        "\n"
        "```gherkin\n"
        "Given the foo component\n"
        "When run is called\n"
        "Then it returns 1\n"
        "```\n"
    )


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
    write(comp / "requirements" / "R-FOO-001.md",
          "# R-FOO-001\n\n**R-FOO-001** — foo MUST be clear.\n")
    write(comp / "requirements" / "R-FOO-002.md",
          "# R-FOO-002\n\n**R-FOO-002** — run() MUST return 1.\n")
    write(comp / "interface" / "library.md", INTERFACE_TEXT + "\n")
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(comp / "acceptance" / "AC-FOO-001.md", acceptance("AC-FOO-001", "R-FOO-001", "llm-judge"))
    write(comp / "acceptance" / "AC-FOO-002.md", acceptance("AC-FOO-002", "R-FOO-002", "generated-test"))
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
    write(repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py", assembler_source())
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source())

    ran = repo_root / "ran.txt"
    committed = (
        header_for_bundle() + "\n"
        "from pathlib import Path\n"
        "\n"
        "\n"
        "def test_writes_ran():\n"
        "    Path(" + repr(str(ran)) + ").write_text('ran\\n')\n"
        "    assert True\n"
    )
    write(repo_root / "verification" / "foo" / "generated-test" / "test_ac_foo_002.py", committed)
    return ran


def test_ac_verify_036(tmp_path):
    repo_root = tmp_path.resolve()
    ran = build_fixture(repo_root)
    assert not ran.exists()

    judge_log = tmp_path / "judge.log"

    def judge(bundle):
        with open(judge_log, "a", encoding="utf-8") as fh:
            fh.write(("exists" if (repo_root / "ran.txt").exists() else "missing") + "\n")
        return {"result": "pass", "rationale": "ok"}

    report = verifier_orchestrator.verify("comp-foo", repo_root, judge=judge)

    assert judge_log.exists(), "judge was never called"
    calls = judge_log.read_text(encoding="utf-8").splitlines()
    assert len(calls) == 1, calls
    assert calls[0] == "exists", "ran.txt did not exist when the judge was called"

    criteria = field(report, "criteria")
    ids = [field(c, "id") for c in criteria]
    assert ids == ["AC-FOO-001", "AC-FOO-002"], ids