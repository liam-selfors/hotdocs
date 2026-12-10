# hotdocs-criterion: sha256:b89e450109da842edd018df624f9f40c740673faccdfe4109556251b19574461
import json
from pathlib import Path

import verifier_orchestrator


CRITERION_ID = "AC-FOO-003b"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_fixture(repo_root, assembler_log):
    comp = repo_root / "specs" / "components" / "foo"

    write(
        repo_root / "specs" / "glossary.md",
        "# Glossary\n\n- **Thing** - a thing.\n",
    )
    write(
        repo_root / "specs" / "product" / "foo.md",
        "---\n"
        "id: P-FOO\n"
        "title: Foo capability\n"
        "status: draft\n"
        "owners: [team-a]\n"
        "---\n"
        "\n"
        "# Foo capability\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Fixture capability.\n",
    )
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
        "Fixture component.\n",
    )
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(
        comp / "requirements" / "R-FOO-003.md",
        "# R-FOO-003\n"
        "\n"
        "**R-FOO-003** \u2014 `bar_value(x)` MUST return `x` unchanged.\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n"
        "\n"
        "```\n"
        "bar_value(x)\n"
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
        "Given the value 3\n"
        "When bar_value is called with it\n"
        "Then the result is 3\n"
        "```\n",
    )

    write(
        repo_root / "gen" / "foo" / "foo.py",
        "def bar_value(x):\n"
        "    return x\n",
    )

    assembler_source = (
        "import json\n"
        "\n"
        "LOG = " + repr(str(assembler_log)) + "\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps({'component_id': component_id, 'criterion_id': criterion_id}) + '\\n')\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': 'R-FOO-003',\n"
        "        'criterion_text': 'Given the value 3\\nWhen bar_value is called with it\\nThen the result is 3',\n"
        "        'requirement_text': 'bar_value(x) MUST return x unchanged.',\n"
        "        'interface': 'bar_value(x)',\n"
        "        'glossary': 'Glossary',\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': '',\n"
        "    }\n"
    )
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source,
    )

    probe_source = (
        "class _ProbeReport:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    return _ProbeReport()\n"
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source)


def make_test_author(author_log):
    def author(bundle):
        with open(author_log, "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"criterion_id": field(bundle, "criterion_id")}) + "\n")
        return {
            "model": "fake-model",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "model_call_error": None,
            "file": {
                "path": "verification/foo/generated-test/test_ac_foo_003b.py",
                "content": (
                    "def test_value_passes_through():\n"
                    "    assert 3 == 3\n"
                ),
            },
        }

    return author


def read_log(path):
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_ac_verify_018_letter_suffixed_criterion_id_passes_unchanged(tmp_path):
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
    assert len(criteria) == 1, criteria
    entry = criteria[0]
    assert entry["id"] == CRITERION_ID
    assert entry["kind"] == "generated-test"
    assert entry["covers"] == "R-FOO-003"

    assembler_calls = read_log(assembler_log)
    assert assembler_calls, "assemble_criterion was never called"
    for call in assembler_calls:
        assert call["criterion_id"] == CRITERION_ID, assembler_calls
        assert call["component_id"] == "comp-foo", assembler_calls

    author_calls = read_log(author_log)
    assert author_calls, "test_author was never called"
    for call in author_calls:
        assert call["criterion_id"] == CRITERION_ID, author_calls