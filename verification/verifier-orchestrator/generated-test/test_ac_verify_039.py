# hotdocs-criterion: sha256:221feebee519b03d712c856adfdff7bafdb0e511a57261b073d82fca356cced6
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
        "Qux is a fixture component.\n",
    )
    write(
        comp / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n"
        "\n"
        "**R-QUX-001** \u2014 qux MUST exist.\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n"
        "\n"
        "The module is `qux`; it declares no callables.\n",
    )
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(
        comp / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n"
        "\n"
        "Covers: R-QUX-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given the qux module\n"
        "When it is imported\n"
        "Then nothing raises\n"
        "```\n",
    )
    write(repo_root / BROKEN_REL, "raise RuntimeError('boom')\n")
    write(
        repo_root / "specs" / "product" / "qux.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [qux-team]\n"
        "---\n"
        "\n"
        "# P-QUX\n"
        "\n"
        "A fixture capability.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\nNothing.\n")
    write(repo_root / "gen" / "qux" / "qux.py", "")

    # spec-bundle-assembler stand-in
    bundle = {
        "component_id": "comp-qux",
        "criterion_id": "AC-QUX-001",
        "covers": "R-QUX-001",
        "criterion_text": "Given the qux module\nWhen it is imported\nThen nothing raises",
        "requirement_text": "R-QUX-001 qux MUST exist.",
        "interface": "The module is qux.",
        "glossary": "Nothing.",
        "dependency_interfaces": {},
        "testing": "",
        "fixtures": {},
    }
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return dict(" + repr(bundle) + ")\n",
    )

    # test-probe stand-in: always ok
    write(
        repo_root / "gen" / "test-probe" / "test_probe.py",
        "class _Report:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    return _Report()\n",
    )


def make_test_author(log_path):
    def test_author(bundle):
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
                "content": "def test_ok():\n    assert True\n",
            },
        }

    return test_author


def test_fixture_import_failure_fails_criterion_as_environment(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)
    log_path = tmp_path / "author_calls.log"

    assert not (repo_root / "verification").exists()

    report = verifier_orchestrator.verify(
        "comp-qux", repo_root, test_author=make_test_author(log_path)
    )

    criteria = field(report, "criteria")
    matching = [c for c in criteria if field(c, "id") == "AC-QUX-001"]
    assert len(matching) == 1, json.dumps(
        [c if isinstance(c, dict) else str(c) for c in criteria], default=str
    )
    crit = matching[0]

    assert field(crit, "result") == "fail"
    assert field(crit, "failure_origin") == "environment"
    detail = field(crit, "failure_detail")
    assert field(detail, "message") == EXPECTED_MESSAGE

    calls = log_path.read_text(encoding="utf-8").splitlines() if log_path.exists() else []
    assert calls == []

    assert field(report, "mutation_score") is None