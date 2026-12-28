# hotdocs-criterion: sha256:75b2a96b2e4f2f5bcd861a5706e69dba9c3140d20bf14c215f0cf39668eba323
import json
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_fixture(repo_root, assembler_log):
    comp = repo_root / "specs" / "components" / "foo"
    write(
        comp / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [team]\n"
        "realizes: [P-FOO]\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Adds one to a number.\n",
    )
    write(
        repo_root / "specs" / "product" / "foo.md",
        "---\n"
        "id: P-FOO\n"
        "title: Foo capability\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "\n"
        "# Foo capability\n"
        "\n"
        "Numbers can be incremented.\n",
    )
    write(
        comp / "requirements" / "R-FOO-003.md",
        "# R-FOO-003\n"
        "\n"
        "**R-FOO-003** — `bar_value(x)` MUST return `x + 1`.\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n"
        "\n"
        "```\n"
        "bar_value(x)\n"
        "```\n"
        "\n"
        "Returns `x + 1`.\n",
    )
    write(
        comp / "acceptance" / "AC-FOO-003b.md",
        "# AC-FOO-003b\n"
        "\n"
        "Covers: R-FOO-003\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given the number 1\n"
        "When bar_value is called with it\n"
        "Then it returns 2\n"
        "```\n",
    )
    write(
        repo_root / "gen" / "foo" / "foo.py",
        "def bar_value(x):\n"
        "    return x + 1\n",
    )
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    with open(" + repr(str(assembler_log)) + ", 'a', encoding='utf-8') as fh:\n"
        "        fh.write(criterion_id + '\\n')\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': 'R-FOO-003',\n"
        "        'criterion_text': 'Given the number 1 When bar_value is called Then it returns 2',\n"
        "        'requirement_text': 'bar_value(x) MUST return x + 1.',\n"
        "        'interface': 'bar_value(x)',\n"
        "        'glossary': '',\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': '',\n"
        "        'fixtures': {},\n"
        "    }\n",
    )
    write(
        repo_root / "gen" / "test-probe" / "test_probe.py",
        "class _Report:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    return _Report()\n",
    )


def make_test_author(author_log):
    test_source = (
        "import foo\n"
        "\n"
        "\n"
        "def test_bar_value():\n"
        "    assert foo.bar_value(1) == 2\n"
    )

    def author(bundle):
        crit = field(bundle, "criterion_id")
        with open(author_log, "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"criterion_id": crit}) + "\n")
        return {
            "component_id": "comp-foo",
            "criterion_id": crit,
            "model": "stand-in",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "model_call_error": None,
            "file": {
                "path": "verification/foo/generated-test/test_ac_foo_003b.py",
                "content": test_source,
            },
            "repair_attempts": 0,
            "probe_findings": [],
        }

    return author


def test_criterion_id_with_letter_suffix_passed_unchanged(tmp_path):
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
    assert len(criteria) == 1
    entry = criteria[0]
    assert field(entry, "id") == "AC-FOO-003b"

    # test_author was called, with a bundle assembled for "AC-FOO-003b"
    assert author_log.is_file(), "test_author was never called"
    author_calls = [
        json.loads(line)
        for line in author_log.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert author_calls, "test_author was never called"
    assert all(c["criterion_id"] == "AC-FOO-003b" for c in author_calls)

    # assemble_criterion was asked for exactly "AC-FOO-003b", never altered
    assert assembler_log.is_file(), "assemble_criterion was never called"
    assembled_ids = [
        line
        for line in assembler_log.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert assembled_ids, "assemble_criterion was never called"
    assert all(i == "AC-FOO-003b" for i in assembled_ids)