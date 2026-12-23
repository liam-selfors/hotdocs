# hotdocs-criterion: sha256:52513baaf5cb8ddb903032760ffdce488c9b7ab47b2bc0710153331b1ac4f246
import json
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def bundle_field(bundle, name):
    if isinstance(bundle, dict):
        return bundle[name]
    try:
        return bundle[name]
    except Exception:
        return getattr(bundle, name)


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
        "owners: [fixture-team]\n"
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
        "owners: [fixture-team]\n"
        "---\n"
        "\n"
        "# P-FOO\n"
        "\n"
        "A fixture capability.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\n- **Thing** - a thing.\n")
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(
        comp / "requirements" / "R-FOO-003.md",
        "# R-FOO-003\n"
        "\n"
        "**R-FOO-003** - The module MUST exist.\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n"
        "\n"
        "The module `foo` exists and exports nothing.\n",
    )
    write(
        comp / "acceptance" / "AC-FOO-003b.md",
        "# AC-FOO-003b\n"
        "\n"
        "Covers: R-FOO-003\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given the module foo\n"
        "When it is imported\n"
        "Then nothing fails\n"
        "```\n",
    )
    write(repo_root / "gen" / "foo" / "foo.py", "")

    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "from pathlib import Path\n"
        "\n"
        "LOG = " + repr(str(assembler_log)) + "\n"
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
        "        'criterion_text': 'Given the module foo When it is imported Then nothing fails',\n"
        "        'requirement_text': 'The module MUST exist.',\n"
        "        'interface': 'The module foo exists.',\n"
        "        'glossary': 'Glossary',\n"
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


def test_suffixed_criterion_id_passed_unchanged(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    logs = tmp_path / "logs"
    logs.mkdir()
    assembler_log = logs / "assembler.log"
    author_log = logs / "author.log"
    build_fixture(repo_root, assembler_log)

    def test_author_stub(bundle):
        cid = bundle_field(bundle, "criterion_id")
        with open(author_log, "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"criterion_id": cid}) + "\n")
        return {
            "component_id": "comp-foo",
            "criterion_id": cid,
            "model": "stub-model",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "file": {
                "path": "verification/foo/generated-test/test_ac_foo_003b.py",
                "content": "def test_passes():\n    assert True\n",
            },
            "model_call_error": None,
            "repair_attempts": 0,
            "probe_findings": [],
        }

    report = verifier_orchestrator.verify("comp-foo", repo_root, test_author=test_author_stub)

    criteria = field(report, "criteria")
    ids = [field(c, "id") for c in criteria]
    assert ids == ["AC-FOO-003b"], ids
    entry = criteria[0]
    assert field(entry, "kind") == "generated-test"
    assert field(entry, "covers") == "R-FOO-003"

    assert author_log.is_file(), "test_author was never called"
    author_calls = [json.loads(line) for line in author_log.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(author_calls) >= 1
    for call in author_calls:
        assert call["criterion_id"] == "AC-FOO-003b"

    assert assembler_log.is_file(), "assemble_criterion was never called"
    assembled = [line for line in assembler_log.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert "AC-FOO-003b" in assembled
    for cid in assembled:
        assert cid == "AC-FOO-003b", assembled