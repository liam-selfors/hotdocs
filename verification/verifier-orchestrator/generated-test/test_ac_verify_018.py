# hotdocs-criterion: sha256:e247092852fd5375e92079f74ced88f7571dbe95d63f48f7bddd2fc791c19d8a
import json
from pathlib import Path

import verifier_orchestrator


CRITERION_ID = "AC-FOO-003b"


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
        "        fh.write(json.dumps({'component_id': component_id, 'criterion_id': criterion_id}) + '\\n')\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': 'R-FOO-003',\n"
        "        'criterion_text': 'Given a value When bar_value is called Then it returns 1',\n"
        "        'requirement_text': 'R-FOO-003 bar_value returns 1.',\n"
        "        'interface': 'bar_value() -> int',\n"
        "        'glossary': 'Glossary.',\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': '',\n"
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


def authored_test_source():
    return (
        "def test_passes():\n"
        "    assert 1 + 1 == 2\n"
    )


def build_fixture(repo_root, assembler_log):
    comp = repo_root / "specs" / "components" / "foo"
    write(
        comp / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [team-a]\n"
        "depends_on: []\n"
        "realizes: [P-FOO]\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Returns a value.\n",
    )
    write(
        comp / "requirements" / "R-FOO-003.md",
        "# R-FOO-003\n"
        "\n"
        "**R-FOO-003** — `bar_value()` MUST return `1`.\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n"
        "\n"
        "```\n"
        "bar_value() -> int\n"
        "```\n",
    )
    write(
        comp / "acceptance" / (CRITERION_ID + ".md"),
        "# " + CRITERION_ID + "\n"
        "\n"
        "Covers: R-FOO-003\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given the foo module\n"
        "When bar_value is called\n"
        "Then it returns 1\n"
        "```\n",
    )
    write(
        repo_root / "specs" / "product" / "P-FOO.md",
        "---\n"
        "id: P-FOO\n"
        "title: Foo capability\n"
        "status: draft\n"
        "owners: [team-a]\n"
        "---\n"
        "\n"
        "# P-FOO\n"
        "\n"
        "Foo capability.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\nNothing here.\n")
    write(
        repo_root / "gen" / "foo" / "foo.py",
        "def bar_value():\n"
        "    return 1\n",
    )
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(assembler_log),
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source())


def make_author(log_path):
    def author(bundle):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"criterion_id": field(bundle, "criterion_id")}) + "\n")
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


def read_log(path):
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_criterion_id_with_letter_suffix_is_kept_exactly(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    logs = tmp_path / "logs"
    logs.mkdir()
    assembler_log = logs / "assembler.log"
    author_log = logs / "author.log"

    build_fixture(repo_root, assembler_log)

    report = verifier_orchestrator.verify(
        "comp-foo", repo_root, test_author=make_author(author_log), mutate=False
    )

    criteria = field(report, "criteria")
    ids = [field(c, "id") for c in criteria]
    assert ids == [CRITERION_ID], ids
    entry = criteria[0]
    assert field(entry, "id") == CRITERION_ID
    assert field(entry, "kind") == "generated-test"

    author_calls = read_log(author_log)
    assert author_calls, "test_author was never called"
    for call in author_calls:
        assert call["criterion_id"] == CRITERION_ID, call

    assembler_calls = read_log(assembler_log)
    assert assembler_calls, "assemble_criterion was never called"
    for call in assembler_calls:
        assert call["criterion_id"] == CRITERION_ID, call
        assert call["component_id"] == "comp-foo", call