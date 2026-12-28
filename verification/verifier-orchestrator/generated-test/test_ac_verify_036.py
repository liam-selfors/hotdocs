# hotdocs-criterion: sha256:9dfa57fd0b6abe5c10479d475d683de2269acabc2c7d7cb63f1ea4868a36782d
import hashlib
import json
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


FENCE = "```"

BUNDLE_KEYS = ("criterion_text", "requirement_text", "interface", "glossary", "testing")


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def bundle_for(criterion_id):
    num = criterion_id.split("-")[-1]
    return {
        "component_id": "comp-foo",
        "criterion_id": criterion_id,
        "covers": "R-FOO-" + num,
        "criterion_text": "Criterion text for " + criterion_id + ".",
        "requirement_text": "Requirement text for R-FOO-" + num + ".",
        "interface": "Foo interface: run() returns 1.",
        "glossary": "Foo glossary.",
        "dependency_interfaces": {},
        "testing": "",
        "fixtures": {},
    }


def header_for(bundle):
    payload = json.dumps(
        {k: bundle[k] for k in BUNDLE_KEYS},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def assembler_source():
    return (
        "def _bundle(criterion_id):\n"
        "    num = criterion_id.split('-')[-1]\n"
        "    return {\n"
        "        'component_id': 'comp-foo',\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': 'R-FOO-' + num,\n"
        "        'criterion_text': 'Criterion text for ' + criterion_id + '.',\n"
        "        'requirement_text': 'Requirement text for R-FOO-' + num + '.',\n"
        "        'interface': 'Foo interface: run() returns 1.',\n"
        "        'glossary': 'Foo glossary.',\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': '',\n"
        "        'fixtures': {},\n"
        "    }\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return _bundle(criterion_id)\n"
    )


def probe_source():
    return (
        "class _Report:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'ok': True, 'findings': []}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    return _Report()\n"
    )


def acceptance_text(criterion_id, covers, kind):
    return (
        "# " + criterion_id + "\n"
        "\n"
        "Covers: " + covers + "\n"
        "Kind: " + kind + "\n"
        "\n"
        + FENCE + "gherkin\n"
        "Given the foo module\n"
        "When run is called\n"
        "Then it returns 1\n"
        + FENCE + "\n"
    )


def build_fixture(repo_root):
    comp = repo_root / "specs" / "components" / "foo"
    write(
        comp / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [foo-team]\n"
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
    write(
        repo_root / "specs" / "product" / "foo.md",
        "---\n"
        "id: P-FOO\n"
        "title: Foo capability\n"
        "status: draft\n"
        "owners: [foo-team]\n"
        "---\n"
        "\n"
        "# P-FOO\n"
        "\n"
        "The foo capability.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\n- **Foo** - a fixture.\n")
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(
        comp / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n\n**R-FOO-001** - The code MUST be clear.\n",
    )
    write(
        comp / "requirements" / "R-FOO-002.md",
        "# R-FOO-002\n\n**R-FOO-002** - `run()` MUST return 1.\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n\n" + FENCE + "\nrun()\n" + FENCE + "\n\n`run()` returns 1.\n",
    )
    write(comp / "acceptance" / "AC-FOO-001.md", acceptance_text("AC-FOO-001", "R-FOO-001", "llm-judge"))
    write(comp / "acceptance" / "AC-FOO-002.md", acceptance_text("AC-FOO-002", "R-FOO-002", "generated-test"))

    write(repo_root / "gen" / "foo" / "foo.py", "def run():\n    return 1\n")
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(),
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source())

    ran = repo_root / "ran.txt"
    committed = (
        header_for(bundle_for("AC-FOO-002")) + "\n"
        "from pathlib import Path\n"
        "\n"
        "\n"
        "def test_writes_ran_file():\n"
        "    try:\n"
        "        Path(" + repr(str(ran)) + ").write_text('ran\\n')\n"
        "    except OSError:\n"
        "        pass\n"
        "    assert True\n"
    )
    write(
        repo_root / "verification" / "foo" / "generated-test" / "test_ac_foo_002.py",
        committed,
    )


def test_judge_runs_after_generated_test_and_report_keeps_order(tmp_path):
    repo_root = tmp_path.resolve()
    build_fixture(repo_root)
    ran = repo_root / "ran.txt"
    assert not ran.exists()

    calls = []

    def judge(bundle):
        calls.append(ran.exists())
        return {"result": "pass", "rationale": "ok"}

    report = verifier_orchestrator.verify("comp-foo", repo_root, judge=judge)

    assert len(calls) == 1, calls
    assert calls[0] is True, "ran.txt did not exist when the judge was called"

    criteria = field(report, "criteria")
    ids = [field(c, "id") for c in criteria]
    assert ids == ["AC-FOO-001", "AC-FOO-002"], ids