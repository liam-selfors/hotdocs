# hotdocs-criterion: sha256:628aeb57635fbeee3c0ba9e2644a469759b9f474c4a986d9ce31441eef1f9395
import json
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


CRITERION_TEXT = (
    "# AC-QUX-001\n"
    "\n"
    "Covers: R-QUX-001\n"
    "Kind: generated-test\n"
    "\n"
    "```gherkin\n"
    "Given a qux module\n"
    "When bar is called with 1\n"
    "Then it returns 1\n"
    "```\n"
)

REQUIREMENT_TEXT = (
    "# R-QUX-001\n"
    "\n"
    "**R-QUX-001** - `bar(x)` MUST return `x`.\n"
)

INTERFACE_TEXT = (
    "# Library\n"
    "\n"
    "```\n"
    "bar(x)\n"
    "```\n"
)


def build_fixture(repo_root):
    write(
        repo_root / "specs" / "glossary.md",
        "# Glossary\n\n- **Qux** - a fixture term.\n",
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
        "The qux capability.\n",
    )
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
        "A fixture component.\n",
    )
    write(comp / "constraints.md", "No constraints.\n")
    write(comp / "requirements" / "R-QUX-001.md", REQUIREMENT_TEXT)
    write(comp / "interface" / "library.md", INTERFACE_TEXT)
    write(comp / "acceptance" / "AC-QUX-001.md", CRITERION_TEXT)
    write(
        comp / "acceptance" / "fixtures" / "broken.py",
        "raise RuntimeError('boom')\n",
    )

    write(repo_root / "gen" / "qux" / "qux.py", "def bar(x):\n    return x\n")

    bundle = {
        "component_id": "comp-qux",
        "criterion_id": "AC-QUX-001",
        "covers": "R-QUX-001",
        "criterion_text": CRITERION_TEXT,
        "requirement_text": REQUIREMENT_TEXT,
        "interface": INTERFACE_TEXT,
        "glossary": "- **Qux** - a fixture term.",
        "dependency_interfaces": {},
        "testing": "",
        "fixtures": {"broken": "raise RuntimeError('boom')\n"},
    }
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "BUNDLE = " + repr(bundle) + "\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return dict(BUNDLE)\n",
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


def make_test_author(log_path):
    def test_author_stand_in(bundle):
        with open(log_path, "a", encoding="utf-8") as handle:
            handle.write("called\n")
        return {
            "model": "fake-model",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "model_call_error": None,
            "file": {
                "path": "verification/qux/generated-test/test_ac_qux_001.py",
                "content": "def test_ok():\n    assert True\n",
            },
        }

    return test_author_stand_in


def test_fixture_import_failure_fails_criterion_as_environment(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)
    assert not (repo_root / "verification" / "qux" / "generated-test").exists()

    log_path = tmp_path / "test_author.log"

    report = verifier_orchestrator.verify(
        "comp-qux", repo_root, test_author=make_test_author(log_path)
    )

    criteria = field(report, "criteria")
    matching = [c for c in criteria if field(c, "id") == "AC-QUX-001"]
    assert len(matching) == 1, criteria
    criterion = matching[0]

    assert field(criterion, "result") == "fail", criterion
    assert field(criterion, "failure_origin") == "environment", criterion
    detail = field(criterion, "failure_detail")
    assert field(detail, "message") == (
        "fixture specs/components/qux/acceptance/fixtures/broken.py "
        "failed to import: RuntimeError: boom"
    ), detail

    calls = log_path.read_text(encoding="utf-8") if log_path.exists() else ""
    assert calls == "", "test_author was called: " + repr(calls)

    assert field(report, "mutation_score") is None

    as_dict = report.to_dict()
    json.dumps(as_dict)
    assert as_dict["mutation_score"] is None