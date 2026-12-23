# hotdocs-criterion: sha256:9a317ac79250e2cdd9285b90991c8d3c91b2767ffcd516359b46b09bfe46289b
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
        repo_root / "specs" / "glossary.md",
        "# Glossary\n\n- **Qux** — a fixture component.\n",
    )
    write(
        repo_root / "specs" / "product" / "qux-capability.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [fixture-team]\n"
        "---\n"
        "\n"
        "# P-QUX\n"
        "\n"
        "A fixture capability.\n",
    )
    write(
        comp / "component.md",
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [fixture-team]\n"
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
    write(
        comp / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n"
        "\n"
        "**R-QUX-001** — `compute_qux()` MUST return 1.\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n"
        "\n"
        "```\n"
        "compute_qux() -> int\n"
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
        "Given the qux module\n"
        "When compute_qux is called\n"
        "Then it returns 1\n"
        "```\n",
    )
    write(
        comp / "acceptance" / "fixtures" / "broken.py",
        "raise RuntimeError('boom')\n",
    )
    write(
        repo_root / "gen" / "qux" / "qux.py",
        "def compute_qux():\n    return 1\n",
    )

    bundle = {
        "component_id": "comp-qux",
        "criterion_id": "AC-QUX-001",
        "covers": "R-QUX-001",
        "criterion_text": "Given the qux module\nWhen compute_qux is called\nThen it returns 1",
        "requirement_text": "**R-QUX-001** — `compute_qux()` MUST return 1.",
        "interface": "compute_qux() -> int",
        "glossary": "- **Qux** — a fixture component.",
        "dependency_interfaces": {},
        "testing": "",
        "fixtures": {"broken": "raise RuntimeError('boom')\n"},
    }
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    bundle = dict(" + repr(bundle) + ")\n"
        "    bundle['component_id'] = component_id\n"
        "    bundle['criterion_id'] = criterion_id\n"
        "    return bundle\n",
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


def make_test_author(log_path):
    def test_author_stand_in(bundle):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("called\n")
        return {
            "model": "fixture-model",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "model_call_error": None,
            "file": {
                "path": "verification/qux/generated-test/test_ac_qux_001.py",
                "content": "import qux\n\n\ndef test_it():\n    assert qux.compute_qux() == 1\n",
            },
        }

    return test_author_stand_in


def test_ac_verify_039_fixture_import_failure_fails_environment(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)

    log_path = tmp_path / "test_author_calls.log"
    stand_in = make_test_author(log_path)

    assert not (repo_root / "verification" / "qux" / "generated-test" / "test_ac_qux_001.py").exists()

    report = verifier_orchestrator.verify("comp-qux", repo_root, test_author=stand_in)

    criteria = field(report, "criteria")
    matching = [c for c in criteria if field(c, "id") == "AC-QUX-001"]
    assert len(matching) == 1, json.dumps([field(c, "id") for c in criteria])
    crit = matching[0]

    assert field(crit, "result") == "fail"
    assert field(crit, "failure_origin") == "environment"
    detail = field(crit, "failure_detail")
    assert field(detail, "message") == (
        "fixture specs/components/qux/acceptance/fixtures/broken.py "
        "failed to import: RuntimeError: boom"
    )

    calls = log_path.read_text(encoding="utf-8").splitlines() if log_path.exists() else []
    assert calls == []

    assert field(report, "mutation_score") is None