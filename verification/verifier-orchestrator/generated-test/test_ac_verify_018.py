# hotdocs-criterion: sha256:ec2515e47c46f4938bdf6863a13bd4281a0d2ca75005d6d5a8a0ae8716df885c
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
        repo_root / "specs" / "product" / "P-FOO.md",
        "---\n"
        "id: P-FOO\n"
        "title: Foo capability\n"
        "status: draft\n"
        "owners: [team-a]\n"
        "---\n"
        "\n"
        "# Foo capability\n"
        "\n"
        "A capability realized by comp-foo.\n",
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
        "Returns a value.\n",
    )
    write(
        comp / "requirements" / "R-FOO-003.md",
        "# R-FOO-003\n"
        "\n"
        "**R-FOO-003** - `bar_value()` MUST return 1.\n",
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
        repo_root / "gen" / "foo" / "foo.py",
        "def bar_value():\n"
        "    return 1\n",
    )

    assembler_source = (
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    with open(" + repr(str(assembler_log)) + ", 'a', encoding='utf-8') as fh:\n"
        "        fh.write(criterion_id + '\\n')\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': 'R-FOO-003',\n"
        "        'criterion_text': 'criterion text for ' + criterion_id,\n"
        "        'requirement_text': " + repr("**R-FOO-003** - `bar_value()` MUST return 1.") + ",\n"
        "        'interface': " + repr("bar_value() -> int") + ",\n"
        "        'glossary': " + repr("Glossary") + ",\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': '',\n"
        "        'fixtures': {},\n"
        "    }\n"
    )
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source,
    )

    probe_source = (
        "class _Report:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    return _Report()\n"
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source)


def make_test_author(author_log):
    content = (
        "import foo\n"
        "\n"
        "def test_bar_value():\n"
        "    assert foo.bar_value() == 1\n"
    )

    def test_author_stub(bundle):
        if isinstance(bundle, dict):
            cid = bundle.get("criterion_id")
        else:
            try:
                cid = bundle["criterion_id"]
            except Exception:
                cid = getattr(bundle, "criterion_id", None)
        with open(author_log, "a", encoding="utf-8") as fh:
            fh.write(str(cid) + "\n")
        return {
            "component_id": "comp-foo",
            "criterion_id": cid,
            "model": "stub-model",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "file": {
                "path": "verification/foo/generated-test/test_ac_foo_003b.py",
                "content": content,
            },
            "model_call_error": None,
            "repair_attempts": 0,
            "probe_findings": [],
        }

    return test_author_stub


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
    ids = [field(c, "id") for c in criteria]
    assert ids == [CRITERION_ID], ids

    entry = criteria[0]
    assert field(entry, "id") == "AC-FOO-003b"
    assert field(entry, "kind") == "generated-test"

    # test_author was called, with a bundle for "AC-FOO-003b".
    assert author_log.is_file(), "test_author was never called"
    author_ids = [l for l in author_log.read_text(encoding="utf-8").splitlines() if l]
    assert author_ids, "test_author was never called"
    assert all(i == "AC-FOO-003b" for i in author_ids), author_ids

    # The bundle was assembled by assemble_criterion for "AC-FOO-003b" exactly.
    assert assembler_log.is_file(), "assemble_criterion was never called"
    assembled_ids = [l for l in assembler_log.read_text(encoding="utf-8").splitlines() if l]
    assert assembled_ids, "assemble_criterion was never called"
    assert all(i == "AC-FOO-003b" for i in assembled_ids), assembled_ids