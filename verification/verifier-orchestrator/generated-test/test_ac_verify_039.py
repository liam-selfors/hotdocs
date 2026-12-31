# hotdocs-criterion: sha256:3bb4cb9cffebb2188c942d475abd4655622269c300197071c349d4430e8bd96b
import json
from pathlib import Path

import verifier_orchestrator


BROKEN_REL = "specs/components/qux/acceptance/fixtures/broken.py"
EXPECTED_MESSAGE = (
    "fixture specs/components/qux/acceptance/fixtures/broken.py "
    "failed to import: RuntimeError: boom"
)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def assembler_source():
    bundle = {
        "component_id": "comp-qux",
        "criterion_id": "AC-QUX-001",
        "covers": "R-QUX-001",
        "criterion_text": "Given a qux value is 1\nWhen qux_value runs\nThen it returns 1",
        "requirement_text": "R-QUX-001 qux_value(x) MUST return x.",
        "interface": "qux_value(x)",
        "glossary": "",
        "dependency_interfaces": {},
        "testing": "",
        "fixtures": {"broken": "raise RuntimeError('boom')\n"},
    }
    return (
        "BUNDLE = " + repr(bundle) + "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    result = dict(BUNDLE)\n"
        "    result['component_id'] = component_id\n"
        "    result['criterion_id'] = criterion_id\n"
        "    return result\n"
    )


def probe_source():
    return (
        "class _Report:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    return _Report()\n"
    )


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
        "Returns its input.\n",
    )
    write(
        comp / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n"
        "\n"
        "**R-QUX-001** - `qux_value(x)` MUST return `x`.\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n"
        "\n"
        "```\n"
        "qux_value(x)\n"
        "```\n",
    )
    write(
        comp / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n"
        "\n"
        "Covers: R-QUX-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a qux value of 1\n"
        "When qux_value is called with it\n"
        "Then it returns 1\n"
        "```\n",
    )
    write(repo_root / BROKEN_REL, "raise RuntimeError('boom')\n")
    write(
        repo_root / "specs" / "product" / "P-QUX.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [qux-team]\n"
        "---\n"
        "\n"
        "# P-QUX\n"
        "\n"
        "Qux returns its input.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n")
    write(
        repo_root / "gen" / "qux" / "qux.py",
        "def qux_value(x):\n"
        "    return x\n",
    )
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(),
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source())


def make_test_author(log_path):
    def test_author_stand_in(bundle):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("called\n")
        return {
            "model": "stand-in",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "model_call_error": None,
            "file": {
                "path": "verification/qux/generated-test/test_ac_qux_001.py",
                "content": "def test_it():\n    assert True\n",
            },
        }

    return test_author_stand_in


def test_fixture_import_failure_fails_criterion_as_environment(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)
    # No cached test exists.
    assert not (
        repo_root / "verification" / "qux" / "generated-test" / "test_ac_qux_001.py"
    ).exists()

    log_path = tmp_path / "test_author_calls.log"
    author = make_test_author(log_path)

    report = verifier_orchestrator.verify("comp-qux", repo_root, test_author=author)

    criteria = field(report, "criteria")
    matching = [c for c in criteria if field(c, "id") == "AC-QUX-001"]
    assert len(matching) == 1, json.dumps([dict(c) for c in criteria], default=str)
    criterion = matching[0]

    assert field(criterion, "result") == "fail"
    assert field(criterion, "failure_origin") == "environment"
    detail = field(criterion, "failure_detail")
    assert field(detail, "message") == EXPECTED_MESSAGE

    calls = log_path.read_text(encoding="utf-8") if log_path.exists() else ""
    assert calls == "", "test_author stand-in was called: " + repr(calls)

    assert field(report, "mutation_score") is None