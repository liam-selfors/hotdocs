# hotdocs-criterion: sha256:ef1cfff63be49ff20c98a42ad29b0ba04d3e5507c3d17105d2067562406451be
import json
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def assembler_source(log_path):
    return (
        "import json\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(criterion_id + '\\n')\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': 'R-FOO-001',\n"
        "        'criterion_text': 'criterion text for ' + criterion_id,\n"
        "        'requirement_text': 'requirement text',\n"
        "        'interface': 'interface text',\n"
        "        'glossary': 'glossary text',\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': '',\n"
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


def authored_test_source():
    return (
        "import foo\n"
        "\n"
        "\n"
        "def test_widget_value():\n"
        "    assert foo.widget_value() == 1\n"
    )


def build_fixture(repo_root, assembler_log):
    comp = repo_root / "specs" / "components" / "foo"
    write(
        comp / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [team]\n"
        "depends_on: []\n"
        "realizes: [P-FOO]\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Returns a widget value.\n",
    )
    write(
        comp / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n"
        "\n"
        "**R-FOO-001** — `widget_value()` MUST return `1`.\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n"
        "\n"
        "```\n"
        "widget_value() -> int\n"
        "```\n",
    )
    write(
        comp / "acceptance" / "AC-FOO-003b.md",
        "# AC-FOO-003b\n"
        "\n"
        "Covers: R-FOO-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given the foo module\n"
        "When widget_value is called\n"
        "Then it returns 1\n"
        "```\n",
    )
    write(
        repo_root / "specs" / "product" / "P-FOO.md",
        "---\n"
        "id: P-FOO\n"
        "title: Foo capability\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "\n"
        "# P-FOO\n"
        "\n"
        "A capability realized by comp-foo.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n")
    write(
        repo_root / "gen" / "foo" / "foo.py",
        "def widget_value():\n"
        "    return 1\n",
    )
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(assembler_log),
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source())


def make_test_author(log_path):
    def author(bundle):
        crit = field(bundle, "criterion_id")
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"criterion_id": crit}) + "\n")
        return {
            "model": "fake-model",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "model_call_error": None,
            "file": {
                "path": "verification/foo/generated-test/test_ac_foo_003b.py",
                "content": authored_test_source(),
            },
        }

    return author


def test_lettered_criterion_id_is_passed_unchanged(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    logs = tmp_path / "logs"
    logs.mkdir()
    assembler_log = logs / "assembler.log"
    author_log = logs / "author.log"

    build_fixture(repo_root, assembler_log)

    report = verifier_orchestrator.verify(
        "comp-foo", repo_root, test_author=make_test_author(author_log)
    )

    criteria = field(report, "criteria")
    ids = [field(c, "id") for c in criteria]
    assert ids == ["AC-FOO-003b"], ids

    entry = criteria[0]
    assert field(entry, "kind") == "generated-test"

    # test_author was called, with a bundle assembled for AC-FOO-003b
    assert author_log.is_file(), "test_author was never called"
    author_calls = [
        json.loads(line)
        for line in author_log.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert author_calls, "test_author was never called"
    for call in author_calls:
        assert call["criterion_id"] == "AC-FOO-003b", call

    # assemble_criterion was called with the exact id, never a mangled one
    assert assembler_log.is_file(), "assemble_criterion was never called"
    assembled = [
        line
        for line in assembler_log.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert assembled, "assemble_criterion was never called"
    assert all(line == "AC-FOO-003b" for line in assembled), assembled