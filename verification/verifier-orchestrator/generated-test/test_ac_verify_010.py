# hotdocs-criterion: sha256:b9da3497416a6c8558cdb57790a369a3855318ccc3c0ed14ff05ec89012e7c21
import json
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_fixture(repo_root):
    comp = repo_root / "specs" / "components" / "qux"
    write(
        comp / "component.md",
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [qux-team]\n"
        "depends_on: []\n"
        "realizes: [P-QUX]\n"
        "---\n"
        "\n"
        "# Qux\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Qux adds one to a number.\n",
    )
    write(
        comp / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n"
        "\n"
        "**R-QUX-001** - `bump(x)` MUST return `x + 1`.\n",
    )
    write(
        comp / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n"
        "\n"
        "Covers: R-QUX-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given the number 1\n"
        "When bump is called with it\n"
        "Then the result is 2\n"
        "```\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n"
        "\n"
        "```\n"
        "bump(x)\n"
        "```\n",
    )
    write(
        repo_root / "specs" / "product" / "qux.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [qux-team]\n"
        "---\n"
        "\n"
        "# Qux capability\n"
        "\n"
        "Numbers can be bumped.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\nNothing here.\n")

    write(repo_root / "gen" / "qux" / "qux.py", "def bump(x):\n    return x + 1\n")

    bundle = {
        "component_id": "comp-qux",
        "criterion_id": "AC-QUX-001",
        "covers": "R-QUX-001",
        "criterion_text": "Given the number 1\nWhen bump is called with it\nThen the result is 2",
        "requirement_text": "**R-QUX-001** - `bump(x)` MUST return `x + 1`.",
        "interface": "# Library\n\n```\nbump(x)\n```",
        "glossary": "# Glossary\n\nNothing here.",
        "dependency_interfaces": {},
        "testing": "",
        "fixtures": {},
    }
    log = repo_root / "assembler.log"
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "import json\n"
        "\n"
        "BUNDLE = json.loads(" + repr(json.dumps(bundle)) + ")\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    with open(" + repr(str(log)) + ", 'a') as fh:\n"
        "        fh.write(criterion_id + '\\n')\n"
        "    result = dict(BUNDLE)\n"
        "    result['component_id'] = component_id\n"
        "    result['criterion_id'] = criterion_id\n"
        "    return result\n",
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


def test_generated_test_with_no_cached_test_and_no_author_fails(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)

    cached = repo_root / "verification" / "qux" / "generated-test" / "test_ac_qux_001.py"
    assert not cached.exists()

    report = verifier_orchestrator.verify("comp-qux", repo_root, judge=None, test_author=None)

    criteria = field(report, "criteria")
    matching = [c for c in criteria if field(c, "id") == "AC-QUX-001"]
    assert len(matching) == 1
    entry = matching[0]
    assert field(entry, "kind") == "generated-test"
    assert field(entry, "result") == "fail"
    assert field(entry, "result") != "skipped"
    assert field(entry, "failure_origin") == "test"
    assert field(report, "overall") == "fail"