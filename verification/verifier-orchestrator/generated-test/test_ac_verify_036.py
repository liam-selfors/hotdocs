# hotdocs-criterion: sha256:605a7c25dfc2ef014a870570418e4101fb02cc6db37041ac9713fa4e73179a80
import hashlib
import json
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


BUNDLE_TEXT = {
    "criterion_text": "Given the fixture When verify runs Then it passes",
    "requirement_text": "R-FOO text",
    "interface": "run() returns 1",
    "glossary": "Glossary text",
    "testing": "",
}


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def header_hex():
    payload = json.dumps(
        {k: BUNDLE_TEXT[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def assembler_source():
    return (
        "COVERS = " + repr({"AC-FOO-001": "R-FOO-001", "AC-FOO-002": "R-FOO-002"}) + "\n"
        "TEXT = " + repr(BUNDLE_TEXT) + "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': COVERS.get(criterion_id, ''),\n"
        "        'criterion_text': TEXT['criterion_text'],\n"
        "        'requirement_text': TEXT['requirement_text'],\n"
        "        'interface': TEXT['interface'],\n"
        "        'glossary': TEXT['glossary'],\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': TEXT['testing'],\n"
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
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    return ProbeReport()\n"
    )


def committed_test_source(ran_path):
    return (
        "# hotdocs-criterion: sha256:" + header_hex() + "\n"
        "from pathlib import Path\n"
        "\n"
        "\n"
        "def test_writes_ran_file():\n"
        "    try:\n"
        "        Path(" + repr(str(ran_path)) + ").write_text('ran\\n')\n"
        "    except OSError:\n"
        "        pass\n"
        "    assert True\n"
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
        "A fixture component.\n",
    )
    write(
        repo_root / "specs" / "product" / "foo.md",
        "---\n"
        "id: P-FOO\n"
        "title: Foo capability\n"
        "status: draft\n"
        "owners: [team-foo]\n"
        "---\n"
        "\n"
        "# Foo capability\n"
        "\n"
        "Foo runs.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\n- **Foo** — a fixture.\n")
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(
        comp / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n\n**R-FOO-001** — The code MUST be clear.\n",
    )
    write(
        comp / "requirements" / "R-FOO-002.md",
        "# R-FOO-002\n\n**R-FOO-002** — `run()` MUST return 1.\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n\n```\nrun() -> int\n```\n\n`run()` returns `1`.\n",
    )
    write(
        comp / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n\n"
        "Covers: R-FOO-001\n"
        "Kind: llm-judge\n\n"
        "```gherkin\n"
        "Given the foo module\n"
        "When a reader reads it\n"
        "Then it is clear\n"
        "```\n",
    )
    write(
        comp / "acceptance" / "AC-FOO-002.md",
        "# AC-FOO-002\n\n"
        "Covers: R-FOO-002\n"
        "Kind: generated-test\n\n"
        "```gherkin\n"
        "Given the foo module\n"
        "When run() is called\n"
        "Then it returns 1\n"
        "```\n",
    )
    write(repo_root / "gen" / "foo" / "foo.py", "def run():\n    return 1\n")
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(),
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source())
    write(
        repo_root / "verification" / "foo" / "generated-test" / "test_ac_foo_002.py",
        committed_test_source(repo_root / "ran.txt"),
    )


def test_ac_verify_036_judge_runs_after_other_criteria(tmp_path):
    repo_root = tmp_path.resolve()
    build_fixture(repo_root)
    ran_path = repo_root / "ran.txt"
    assert not ran_path.exists()

    calls = []

    def judge(bundle):
        calls.append(ran_path.exists())
        return {"result": "pass", "rationale": "ok"}

    report = verifier_orchestrator.verify("comp-foo", repo_root, judge=judge)

    assert len(calls) == 1, "judge called " + repr(len(calls)) + " times"
    assert calls[0] is True, "ran.txt did not exist when the judge was called"

    ids = [field(c, "id") for c in field(report, "criteria")]
    assert ids == ["AC-FOO-001", "AC-FOO-002"]