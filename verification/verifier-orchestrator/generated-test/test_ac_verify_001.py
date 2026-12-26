# hotdocs-criterion: sha256:c259a36d3868fde4f3668d0c0d135281a4ccb40ad9e909aca2992ba64ec27596
import json
from pathlib import Path

import pytest

import verifier_orchestrator


CRITERION_ID = "AC-QUX-001"
COVERS = "R-QUX-001"
COMPONENT_ID = "comp-qux"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def compiled_source(expected_value):
    return (
        "import qux\n"
        "\n"
        "\n"
        "def test_ac_qux_001():\n"
        "    result = qux.value()\n"
        "    assert result == " + repr(expected_value) + "\n"
    )


def compiler_source(log_path, emitted_source):
    return (
        "from dataclasses import dataclass, field\n"
        "from pathlib import Path\n"
        "\n"
        "GATE_VERSION = 'criterion-compiler@1.0.0'\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "SOURCE = " + repr(emitted_source) + "\n"
        "CRITERION_ID = " + repr(CRITERION_ID) + "\n"
        "COVERS = " + repr(COVERS) + "\n"
        "\n"
        "\n"
        "def _log(text):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(text + '\\n')\n"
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
        "def compile_criterion(criterion, surface=None):\n"
        "    if isinstance(criterion, dict):\n"
        "        cid = criterion['criterion_id']\n"
        "    else:\n"
        "        cid = getattr(criterion, 'criterion_id')\n"
        "    _log('compile_criterion ' + str(cid))\n"
        "    return {'status': 'compiled', 'source': SOURCE}\n"
        "\n"
        "\n"
        "def compile(component_id, repo_root, target='pytest', out_dir=None):\n"
        "    repo_root = Path(repo_root)\n"
        "    slug = component_id[len('comp-'):] if component_id.startswith('comp-') else component_id\n"
        "    if out_dir is not None:\n"
        "        out = Path(out_dir)\n"
        "    else:\n"
        "        out = repo_root / 'verification' / slug / 'compiled'\n"
        "    out.mkdir(parents=True, exist_ok=True)\n"
        "    path = out / ('test_' + CRITERION_ID.lower().replace('-', '_') + '.py')\n"
        "    path.write_text(SOURCE, encoding='utf-8')\n"
        "    try:\n"
        "        rel = path.resolve().relative_to(repo_root.resolve()).as_posix()\n"
        "    except ValueError:\n"
        "        rel = str(path)\n"
        "    _log('compile ' + str(component_id) + ' ' + CRITERION_ID)\n"
        "    return CompileReport(\n"
        "        outputs=[{'criterion_id': CRITERION_ID, 'covers': COVERS, 'status': 'compiled', 'file': rel}],\n"
        "        gate_version=GATE_VERSION,\n"
        "        summary={'compiled': 1, 'errors': 0, 'skipped_non_compiled_kind': 0},\n"
        "    )\n"
    )


def assembler_source():
    return (
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': " + repr(COVERS) + ",\n"
        "        'criterion_text': 'Given a seed is 1 When qux.value is invoked with [] Then answer equals 7',\n"
        "        'requirement_text': 'qux.value MUST return 7.',\n"
        "        'interface': 'value() -> int',\n"
        "        'glossary': '',\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': '',\n"
        "        'fixtures': {},\n"
        "    }\n"
    )


def probe_source():
    return (
        "class _ProbeReport:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    return _ProbeReport()\n"
    )


def build_fixture(tmp_path, expected_value):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "compiler.log"

    write(
        repo_root / "specs" / "glossary.md",
        "# Glossary\n\n- **Qux** — the fixture component.\n",
    )
    write(
        repo_root / "specs" / "product" / "P-QUX.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [team-qux]\n"
        "---\n"
        "\n"
        "# Qux capability\n"
        "\n"
        "Qux returns a value.\n",
    )
    comp = repo_root / "specs" / "components" / "qux"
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
        "Returns a value.\n",
    )
    write(
        comp / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n\n**R-QUX-001** — `value()` MUST return `7`.\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n\n```\nvalue() -> int\n```\n",
    )
    write(
        comp / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n"
        "\n"
        "Covers: R-QUX-001\n"
        "Kind: compiled\n"
        "\n"
        "```gherkin\n"
        "Given a seed is 1\n"
        "When qux.value is invoked with []\n"
        "Then answer equals 7\n"
        "```\n",
    )

    write(
        repo_root / "gen" / "qux" / "qux.py",
        "def value():\n    return 7\n",
    )
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(),
    )
    write(
        repo_root / "gen" / "test-probe" / "test_probe.py",
        probe_source(),
    )
    write(
        repo_root / "pipeline" / "criterion-compiler" / "criterion_compiler.py",
        compiler_source(log_path, compiled_source(expected_value)),
    )
    return repo_root, log_path


@pytest.mark.parametrize(
    "expected_value, expected_result",
    [(7, "pass"), (8, "fail")],
)
def test_compiled_criterion_invokes_compiler_and_reports_result(
    tmp_path, expected_value, expected_result
):
    repo_root, log_path = build_fixture(tmp_path, expected_value)

    report = verifier_orchestrator.verify(COMPONENT_ID, repo_root)

    # The mock compiler was invoked for that criterion.
    assert log_path.is_file(), "the mock criterion-compiler was never invoked"
    lines = [line for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert lines, "the mock criterion-compiler was never invoked"
    assert any(CRITERION_ID in line for line in lines), lines

    # Its pass/fail result appears in the report under that criterion's id.
    criteria = field(report, "criteria")
    entries = [c for c in criteria if field(c, "id") == CRITERION_ID]
    assert len(entries) == 1, json.dumps(
        [{"id": field(c, "id"), "result": field(c, "result")} for c in criteria]
    )
    entry = entries[0]
    assert field(entry, "kind") == "compiled"
    assert field(entry, "covers") == COVERS
    assert field(entry, "result") == expected_result, repr(entry)