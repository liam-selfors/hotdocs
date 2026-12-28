# hotdocs-criterion: sha256:5c500d672c5adb82ed8abc39d012a7dd5277ce975567a156ef775e85067edc72
"""AC-VERIFY-001: a compiled-kind criterion is compiled by the (mock)
criterion-compiler, and its pass/fail result is reported under its id."""

import json
from pathlib import Path

import pytest

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def emitted_source(expected_value):
    return (
        "import qux\n"
        "\n"
        "\n"
        "def test_ac_qux_001():\n"
        "    result = qux.double(2)\n"
        "    assert result == " + repr(expected_value) + "\n"
    )


def compiler_source(log_path, source):
    return (
        "from dataclasses import dataclass, field\n"
        "from pathlib import Path\n"
        "\n"
        "GATE_VERSION = 'criterion-compiler@1.0.0'\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "SOURCE = " + repr(source) + "\n"
        "\n"
        "\n"
        "def _log(line):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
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
        "def _get(value, name, default=None):\n"
        "    if isinstance(value, dict):\n"
        "        return value.get(name, default)\n"
        "    return getattr(value, name, default)\n"
        "\n"
        "\n"
        "def compile_criterion(criterion, surface=None):\n"
        "    _log('compile_criterion ' + str(_get(criterion, 'criterion_id', '')))\n"
        "    return {'status': 'compiled', 'source': SOURCE}\n"
        "\n"
        "\n"
        "def compile(component_id, repo_root, target='pytest', out_dir=None):\n"
        "    _log('compile ' + str(component_id))\n"
        "    repo_root = Path(repo_root)\n"
        "    slug = component_id[5:] if component_id.startswith('comp-') else component_id\n"
        "    out = Path(out_dir) if out_dir is not None else repo_root / 'verification' / slug / 'compiled'\n"
        "    out.mkdir(parents=True, exist_ok=True)\n"
        "    path = out / 'test_ac_qux_001.py'\n"
        "    path.write_text(SOURCE, encoding='utf-8')\n"
        "    try:\n"
        "        rel = str(path.resolve().relative_to(repo_root.resolve()))\n"
        "    except ValueError:\n"
        "        rel = str(path.resolve())\n"
        "    outputs = [{\n"
        "        'criterion_id': 'AC-QUX-001',\n"
        "        'covers': 'R-QUX-001',\n"
        "        'status': 'compiled',\n"
        "        'file': rel,\n"
        "    }]\n"
        "    return CompileReport(\n"
        "        outputs=outputs,\n"
        "        gate_version=GATE_VERSION,\n"
        "        summary={'compiled': 1, 'errors': 0, 'skipped_non_compiled_kind': 0},\n"
        "    )\n"
    )


def assembler_source(criterion_text, requirement_text, interface_text):
    return (
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': 'R-QUX-001',\n"
        "        'criterion_text': " + repr(criterion_text) + ",\n"
        "        'requirement_text': " + repr(requirement_text) + ",\n"
        "        'interface': " + repr(interface_text) + ",\n"
        "        'glossary': '',\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': '',\n"
        "        'fixtures': {},\n"
        "    }\n"
    )


PROBE_SOURCE = (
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


def build_fixture(repo_root, log_path, expected_value):
    comp = repo_root / "specs" / "components" / "qux"
    write(
        comp / "component.md",
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [team]\n"
        "depends_on: []\n"
        "realizes: [P-QUX]\n"
        "---\n"
        "\n"
        "# Qux\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Doubles numbers.\n",
    )
    write(
        repo_root / "specs" / "product" / "qux.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "\n"
        "# P-QUX\n"
        "\n"
        "Users can double numbers.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\n- **Qux** — a doubler.\n")
    requirement_text = (
        "# R-QUX-001\n"
        "\n"
        "**R-QUX-001** — `double(x)` MUST return twice `x`.\n"
    )
    write(comp / "requirements" / "R-QUX-001.md", requirement_text)
    interface_text = (
        "# Library\n"
        "\n"
        "```\n"
        "double(x)\n"
        "```\n"
    )
    write(comp / "interface" / "library.md", interface_text)
    criterion_text = (
        "# AC-QUX-001\n"
        "\n"
        "Covers: R-QUX-001\n"
        "Kind: compiled\n"
        "\n"
        "```gherkin\n"
        "Given a n is 2\n"
        "When double is invoked with [n]\n"
        "Then result equals 4\n"
        "```\n"
    )
    write(comp / "acceptance" / "AC-QUX-001.md", criterion_text)

    write(
        repo_root / "gen" / "qux" / "qux.py",
        "def double(x):\n"
        "    return x * 2\n",
    )

    write(
        repo_root / "pipeline" / "criterion-compiler" / "criterion_compiler.py",
        compiler_source(log_path, emitted_source(expected_value)),
    )
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(criterion_text, requirement_text, interface_text),
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", PROBE_SOURCE)


@pytest.mark.parametrize(
    "asserted_value, expected_result",
    [(4, "pass"), (5, "fail")],
)
def test_compiled_criterion_uses_mock_compiler_and_reports_result(
    tmp_path, asserted_value, expected_result
):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "compiler.log"
    build_fixture(repo_root, log_path, asserted_value)

    report = verifier_orchestrator.verify("comp-qux", repo_root)

    # The mock compiler was invoked for that criterion.
    assert log_path.is_file(), "mock criterion-compiler was never invoked"
    lines = [l for l in log_path.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert lines, "mock criterion-compiler was never invoked"
    assert any(
        ("AC-QUX-001" in line) or (line.strip() == "compile comp-qux")
        for line in lines
    ), lines

    # Its pass/fail result appears under that criterion's id.
    criteria = field(report, "criteria")
    matching = [c for c in criteria if field(c, "id") == "AC-QUX-001"]
    assert len(matching) == 1, criteria
    entry = matching[0]
    assert field(entry, "kind") == "compiled"
    assert field(entry, "covers") == "R-QUX-001"
    assert field(entry, "result") == expected_result

    # Same in the JSON form.
    data = json.loads(json.dumps(report.to_dict()))
    json_entries = [c for c in data["criteria"] if c["id"] == "AC-QUX-001"]
    assert len(json_entries) == 1
    assert json_entries[0]["result"] == expected_result