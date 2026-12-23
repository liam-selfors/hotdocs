# hotdocs-criterion: sha256:242d6cc422ae6f94234a43e8a1070e510caf252d0dab78c84a0eef87e622f3bf
"""AC-VERIFY-001: a compiled-kind criterion is dispatched to criterion-compiler,
its emitted test is executed against gen/<component>/, and the pass/fail result
appears in the report under that criterion's id."""

import importlib.util
import sys
from pathlib import Path

import pytest

import verifier_orchestrator


COMPONENT_ID = "comp-qux"
SLUG = "qux"
MODULE = "qux"
CRITERION_ID = "AC-QUX-001"
REQUIREMENT_ID = "R-QUX-001"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def emitted_test_source(expected):
    return (
        "import " + MODULE + "\n"
        "\n"
        "\n"
        "def test_ac_qux_001():\n"
        "    assert " + MODULE + ".compute(2) == " + repr(expected) + "\n"
    )


def compiler_source(log_path, test_source):
    return (
        "import os\n"
        "from dataclasses import dataclass, field\n"
        "from pathlib import Path\n"
        "\n"
        "GATE_VERSION = 'criterion-compiler@1.0.0'\n"
        "\n"
        "LOG_PATH = " + repr(str(log_path)) + "\n"
        "TEST_SOURCE = " + repr(test_source) + "\n"
        "CRITERION_ID = " + repr(CRITERION_ID) + "\n"
        "COVERS = " + repr(REQUIREMENT_ID) + "\n"
        "\n"
        "\n"
        "def _log(line):\n"
        "    with open(LOG_PATH, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(line + '\\n')\n"
        "\n"
        "\n"
        "@dataclass\n"
        "class ParsedCriterion:\n"
        "    criterion_id: str = ''\n"
        "    covers: str = ''\n"
        "    kind: str = ''\n"
        "    gherkin: str = ''\n"
        "    file: str = ''\n"
        "\n"
        "\n"
        "@dataclass\n"
        "class InterfaceSurface:\n"
        "    functions: dict = field(default_factory=dict)\n"
        "    types: dict = field(default_factory=dict)\n"
        "    module_name: str = ''\n"
        "\n"
        "\n"
        "@dataclass\n"
        "class CompileReport:\n"
        "    outputs: list = field(default_factory=list)\n"
        "    gate_version: str = GATE_VERSION\n"
        "    summary: dict = field(default_factory=dict)\n"
        "\n"
        "\n"
        "def _get(value, name):\n"
        "    return value[name] if isinstance(value, dict) else getattr(value, name)\n"
        "\n"
        "\n"
        "def compile_criterion(criterion, surface=None):\n"
        "    _log('compile_criterion ' + str(_get(criterion, 'criterion_id')))\n"
        "    return {'status': 'compiled', 'source': TEST_SOURCE}\n"
        "\n"
        "\n"
        "def compile(component_id, repo_root, target='pytest', out_dir=None):\n"
        "    _log('compile ' + str(component_id) + ' ' + CRITERION_ID)\n"
        "    repo_root = Path(repo_root)\n"
        "    slug = component_id[len('comp-'):] if component_id.startswith('comp-') else component_id\n"
        "    out = Path(out_dir) if out_dir is not None else repo_root / 'verification' / slug / 'compiled'\n"
        "    if not out.is_absolute():\n"
        "        out = repo_root / out\n"
        "    out.mkdir(parents=True, exist_ok=True)\n"
        "    name = 'test_' + CRITERION_ID.lower().replace('-', '_') + '.py'\n"
        "    target_file = out / name\n"
        "    target_file.write_text(TEST_SOURCE, encoding='utf-8')\n"
        "    try:\n"
        "        rel = target_file.resolve().relative_to(repo_root.resolve()).as_posix()\n"
        "    except ValueError:\n"
        "        rel = str(target_file.resolve())\n"
        "    outputs = [{'criterion_id': CRITERION_ID, 'covers': COVERS,\n"
        "                'status': 'compiled', 'file': rel}]\n"
        "    return CompileReport(outputs=outputs, gate_version=GATE_VERSION,\n"
        "                         summary={'compiled': 1, 'errors': 0,\n"
        "                                  'skipped_non_compiled_kind': 0})\n"
    )


def assembler_source():
    return (
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': " + repr(REQUIREMENT_ID) + ",\n"
        "        'criterion_text': 'criterion text',\n"
        "        'requirement_text': 'requirement text',\n"
        "        'interface': 'compute(x) -> int',\n"
        "        'glossary': 'glossary',\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': '',\n"
        "        'fixtures': {},\n"
        "    }\n"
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
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    return _Report()\n"
    )


def build_fixture(repo_root, log_path, expected):
    comp = repo_root / "specs" / "components" / SLUG
    write(
        comp / "component.md",
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [team-qux]\n"
        "depends_on: []\n"
        "realizes: [P-QUX]\n"
        "---\n"
        "\n"
        "# Qux\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Doubles a number.\n",
    )
    write(
        comp / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n"
        "\n"
        "**R-QUX-001** — `compute(x)` MUST return twice `x`.\n",
    )
    write(
        comp / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n"
        "\n"
        "Covers: R-QUX-001\n"
        "Kind: compiled\n"
        "\n"
        "```gherkin\n"
        "Given a value is 2\n"
        "When compute is invoked with [2]\n"
        "Then value equals 2\n"
        "```\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n"
        "\n"
        "```\n"
        "compute(x)\n"
        "```\n",
    )
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(
        repo_root / "specs" / "product" / "qux.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [team-qux]\n"
        "---\n"
        "\n"
        "# P-QUX\n"
        "\n"
        "Doubling numbers.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\n- **Qux** — a doubler.\n")

    write(
        repo_root / "gen" / SLUG / (MODULE + ".py"),
        "def compute(x):\n"
        "    return x * 2\n",
    )

    write(
        repo_root / "pipeline" / "criterion-compiler" / "criterion_compiler.py",
        compiler_source(log_path, emitted_test_source(expected)),
    )
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(),
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source())


@pytest.mark.parametrize(
    "expected, want",
    [(4, "pass"), (5, "fail")],
    ids=["emitted-test-passes", "emitted-test-fails"],
)
def test_compiled_criterion_is_compiled_run_and_reported(tmp_path, expected, want):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "compiler_calls.log"
    build_fixture(repo_root, log_path, expected)

    report = verifier_orchestrator.verify(COMPONENT_ID, repo_root)

    # The mock compiler was invoked, and for that criterion.
    assert log_path.is_file(), "mock criterion-compiler was never invoked"
    lines = [l for l in log_path.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert lines, "mock criterion-compiler was never invoked"
    assert any(CRITERION_ID in line for line in lines), lines

    # Its pass/fail result appears under that criterion's id.
    criteria = field(report, "criteria")
    matching = [c for c in criteria if field(c, "id") == CRITERION_ID]
    assert len(matching) == 1, criteria
    entry = matching[0]
    assert field(entry, "kind") == "compiled"
    assert field(entry, "covers") == REQUIREMENT_ID
    assert field(entry, "result") == want, entry