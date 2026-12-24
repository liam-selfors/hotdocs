# hotdocs-criterion: sha256:351d26bf8b02b0c926acde43f1c99b98adeff528f170daeb227e3399e5ea16e2
import json
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_fixture(repo_root, assemble_log):
    write(
        repo_root / "specs" / "glossary.md",
        "# Glossary\n\n- **Widget** — a thing.\n",
    )
    write(
        repo_root / "specs" / "product" / "foo.md",
        "---\n"
        "id: P-FOO\n"
        "title: Foo capability\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "# P-FOO\n\n"
        "Foo does things.\n",
    )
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
        "# Foo\n\n"
        "## Purpose\n\n"
        "A fixture component.\n",
    )
    write(
        comp / "requirements" / "R-FOO-003.md",
        "# R-FOO-003\n\n"
        "**R-FOO-003** — The component MUST exist.\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n\n"
        "The module `foo` defines nothing callable.\n",
    )
    write(
        comp / "acceptance" / "AC-FOO-003b.md",
        "# AC-FOO-003b\n\n"
        "Covers: R-FOO-003\n"
        "Kind: generated-test\n\n"
        "```gherkin\n"
        "Given the foo module\n"
        "When its test runs\n"
        "Then the test passes\n"
        "```\n",
    )
    write(repo_root / "gen" / "foo" / "foo.py", "")

    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "LOG = " + repr(str(assemble_log)) + "\n"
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
        "        'covers': 'R-FOO-003',\n"
        "        'criterion_text': 'Given the foo module When its test runs Then the test passes',\n"
        "        'requirement_text': 'The component MUST exist.',\n"
        "        'interface': 'The module foo defines nothing callable.',\n"
        "        'glossary': 'Widget: a thing.',\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': '',\n"
        "        'fixtures': {},\n"
        "    }\n",
    )

    write(
        repo_root / "gen" / "test-probe" / "test_probe.py",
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
        "    return ProbeReport()\n",
    )


def characterization_source():
    return (
        "def test_passes():\n"
        "    assert True\n"
    )


def make_test_author(author_log):
    def test_author(bundle):
        criterion_id = field(bundle, "criterion_id")
        with open(author_log, "a", encoding="utf-8") as fh:
            fh.write(criterion_id + "\n")
        return {
            "component_id": "comp-foo",
            "criterion_id": criterion_id,
            "model": "fake-model",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "file": {
                "path": "verification/foo/generated-test/test_ac_foo_003b.py",
                "content": characterization_source(),
            },
            "model_call_error": None,
            "repair_attempts": 0,
            "probe_findings": [],
        }

    return test_author


def test_criterion_id_with_letter_suffix_is_kept_exactly(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    logs = tmp_path / "logs"
    logs.mkdir()
    assemble_log = logs / "assemble.log"
    author_log = logs / "author.log"

    build_fixture(repo_root, assemble_log)

    report = verifier_orchestrator.verify(
        "comp-foo", repo_root, test_author=make_test_author(author_log)
    )

    criteria = field(report, "criteria")
    assert len(criteria) == 1, criteria
    entry = criteria[0]
    assert field(entry, "id") == "AC-FOO-003b"
    assert field(entry, "kind") == "generated-test"

    # test_author was called, with a bundle for exactly "AC-FOO-003b".
    assert author_log.is_file(), "test_author was never called"
    author_ids = [l for l in author_log.read_text(encoding="utf-8").splitlines() if l]
    assert author_ids, "test_author was never called"
    assert all(i == "AC-FOO-003b" for i in author_ids), author_ids

    # The bundle was assembled for exactly "AC-FOO-003b", never a variant.
    assert assemble_log.is_file(), "assemble_criterion was never called"
    assembled_ids = [l for l in assemble_log.read_text(encoding="utf-8").splitlines() if l]
    assert "AC-FOO-003b" in assembled_ids, assembled_ids
    assert all(i == "AC-FOO-003b" for i in assembled_ids), assembled_ids

    assert "test_authoring" in entry if isinstance(entry, dict) else hasattr(entry, "test_authoring")

    as_dict = report.to_dict()
    json.dumps(as_dict)
    assert [c["id"] for c in as_dict["criteria"]] == ["AC-FOO-003b"]