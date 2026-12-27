# hotdocs-criterion: sha256:17f03c61f40c64b315e940b7f62efa902f0c79009ad042073dc14f726aed0ee9
import json
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_fixture(repo_root, assemble_log, author_log):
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
        repo_root / "specs" / "product" / "P-FOO.md",
        "---\n"
        "id: P-FOO\n"
        "title: Foo capability\n"
        "status: draft\n"
        "owners: [team-foo]\n"
        "---\n"
        "\n"
        "# P-FOO\n"
        "\n"
        "A fixture capability.\n",
    )
    write(
        comp / "requirements" / "R-FOO-003.md",
        "# R-FOO-003\n"
        "\n"
        "**R-FOO-003** \u2014 `bar_value()` MUST return 1.\n",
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
        comp / "acceptance" / "AC-FOO-003b.md",
        "# AC-FOO-003b\n"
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
        repo_root / "gen" / "foo" / "foo.py",
        "def bar_value():\n"
        "    return 1\n",
    )

    assembler_src = (
        "import json\n"
        "\n"
        "LOG = " + repr(str(assemble_log)) + "\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps({'component_id': component_id, 'criterion_id': criterion_id}) + '\\n')\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': 'R-FOO-003',\n"
        "        'criterion_text': 'Given the foo module When bar_value is called Then it returns 1',\n"
        "        'requirement_text': 'R-FOO-003 bar_value() MUST return 1.',\n"
        "        'interface': 'bar_value() -> int',\n"
        "        'glossary': '',\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': '',\n"
        "        'fixtures': {},\n"
        "    }\n"
    )
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_src,
    )

    probe_src = (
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
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_src)


def bundle_field(bundle, name):
    if isinstance(bundle, dict):
        return bundle[name]
    try:
        return bundle[name]
    except Exception:
        return getattr(bundle, name)


def test_criterion_id_with_letter_suffix_passed_unchanged(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    logs = tmp_path / "logs"
    logs.mkdir()
    assemble_log = logs / "assemble.log"
    author_log = logs / "author.log"
    build_fixture(repo_root, assemble_log, author_log)

    test_content = "def test_bar_value_ok():\n    assert True\n"

    def test_author(bundle):
        with open(author_log, "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"criterion_id": bundle_field(bundle, "criterion_id")}) + "\n")
        return {
            "component_id": "comp-foo",
            "criterion_id": bundle_field(bundle, "criterion_id"),
            "model": "fake-model",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "model_call_error": None,
            "file": {
                "path": "verification/foo/generated-test/test_ac_foo_003b.py",
                "content": test_content,
            },
            "repair_attempts": 0,
            "probe_findings": [],
        }

    report = verifier_orchestrator.verify("comp-foo", repo_root, test_author=test_author)

    criteria = field(report, "criteria")
    ids = [field(c, "id") for c in criteria]
    assert ids == ["AC-FOO-003b"], ids
    entry = criteria[0]
    assert field(entry, "id") == "AC-FOO-003b"
    assert field(entry, "kind") == "generated-test"

    # test_author was called, with a bundle assembled for "AC-FOO-003b"
    assert author_log.is_file(), "test_author was never called"
    author_calls = [json.loads(line) for line in author_log.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert author_calls, "test_author was never called"
    for call in author_calls:
        assert call["criterion_id"] == "AC-FOO-003b", call

    # the assembler was asked for exactly "AC-FOO-003b", never a normalized form
    assert assemble_log.is_file(), "assemble_criterion was never called"
    assemble_calls = [json.loads(line) for line in assemble_log.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert assemble_calls, "assemble_criterion was never called"
    for call in assemble_calls:
        assert call["criterion_id"] == "AC-FOO-003b", call
        assert call["component_id"] == "comp-foo", call