# hotdocs-criterion: sha256:4c74323e2035da031f78c22f42e7d06acc1d200b0d763c0afefb953a80365f6c
import importlib.util
import sys
from pathlib import Path

import pytest

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def compiled_test_source(expected):
    return (
        "import qux\n"
        "\n"
        "\n"
        "def test_value():\n"
        "    assert qux.value() == " + repr(expected) + "\n"
    )


def compiler_source(log_path, test_source):
    return (
        "import dataclasses\n"
        "from pathlib import Path\n"
        "\n"
        "GATE_VERSION = 'criterion-compiler@1.0.0'\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "SOURCE = " + repr(test_source) + "\n"
        "\n"
        "\n"
        "def _log(line):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(line + '\\n')\n"
        "\n"
        "\n"
        "@dataclasses.dataclass\n"
        "class ParsedCriterion:\n"
        "    criterion_id: str = ''\n"
        "    covers: str = ''\n"
        "    kind: str = ''\n"
        "    gherkin: str = ''\n"
        "    file: str = ''\n"
        "\n"
        "\n"
        "@dataclasses.dataclass\n"
        "class InterfaceSurface:\n"
        "    functions: dict = dataclasses.field(default_factory=dict)\n"
        "    types: dict = dataclasses.field(default_factory=dict)\n"
        "    module_name: str = ''\n"
        "\n"
        "\n"
        "@dataclasses.dataclass\n"
        "class CompileReport:\n"
        "    outputs: list = dataclasses.field(default_factory=list)\n"
        "    gate_version: str = GATE_VERSION\n"
        "    summary: dict = dataclasses.field(default_factory=dict)\n"
        "\n"
        "\n"
        "def compile_criterion(criterion, surface=None):\n"
        "    if isinstance(criterion, dict):\n"
        "        cid = criterion.get('criterion_id')\n"
        "    else:\n"
        "        cid = getattr(criterion, 'criterion_id', None)\n"
        "    _log('compile_criterion ' + str(cid))\n"
        "    return {'status': 'compiled', 'source': SOURCE}\n"
        "\n"
        "\n"
        "def compile(component_id, repo_root, target='pytest', out_dir=None):\n"
        "    _log('compile ' + str(component_id))\n"
        "    repo_root = Path(repo_root)\n"
        "    slug = component_id[len('comp-'):] if component_id.startswith('comp-') else component_id\n"
        "    out = Path(out_dir) if out_dir is not None else repo_root / 'verification' / slug / 'compiled'\n"
        "    if not out.is_absolute():\n"
        "        out = repo_root / out\n"
        "    out.mkdir(parents=True, exist_ok=True)\n"
        "    target_file = out / 'test_ac_qux_001.py'\n"
        "    target_file.write_text(SOURCE, encoding='utf-8')\n"
        "    try:\n"
        "        rel = str(target_file.resolve().relative_to(repo_root.resolve()))\n"
        "    except ValueError:\n"
        "        rel = str(target_file.resolve())\n"
        "    return CompileReport(\n"
        "        outputs=[{'criterion_id': 'AC-QUX-001', 'covers': 'R-QUX-001',\n"
        "                  'status': 'compiled', 'file': rel}],\n"
        "        gate_version=GATE_VERSION,\n"
        "        summary={'compiled': 1, 'errors': 0, 'skipped_non_compiled_kind': 0},\n"
        "    )\n"
    )


def assembler_source():
    return (
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': 'R-QUX-001',\n"
        "        'criterion_text': 'Given a seed is 1 When value is invoked with [] Then value equals 7',\n"
        "        'requirement_text': 'value() MUST return 7.',\n"
        "        'interface': 'value() -> int',\n"
        "        'glossary': 'Glossary.',\n"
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


def build_fixture(repo_root, expected):
    log_path = repo_root / "compiler.log"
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
        "# R-QUX-001\n\n**R-QUX-001** \u2014 `value()` MUST return 7.\n",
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
        "When value is invoked with []\n"
        "Then value equals 7\n"
        "```\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n\n```\nvalue() -> int\n```\n",
    )
    write(comp / "constraints.md", "No constraints.\n")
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
        "Provides a value.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\nNothing here.\n")
    write(
        repo_root / "gen" / "qux" / "qux.py",
        "def value():\n    return 7\n",
    )
    write(
        repo_root / "pipeline" / "criterion-compiler" / "criterion_compiler.py",
        compiler_source(log_path, compiled_test_source(expected)),
    )
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(),
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source())
    return log_path


@pytest.mark.parametrize(
    "expected, want",
    [(7, "pass"), (8, "fail")],
)
def test_compiled_criterion_uses_compiler_and_reports_result(tmp_path, expected, want):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = build_fixture(repo_root, expected)

    report = verifier_orchestrator.verify("comp-qux", repo_root, mutate=False)

    # The mock compiler was invoked for that criterion.
    assert log_path.is_file(), "mock criterion-compiler was never invoked"
    lines = [l for l in log_path.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert any(
        l == "compile_criterion AC-QUX-001" or l == "compile comp-qux" for l in lines
    ), lines

    # Its pass/fail result appears under the criterion's id.
    criteria = field(report, "criteria")
    entries = [c for c in criteria if field(c, "id") == "AC-QUX-001"]
    assert len(entries) == 1, criteria
    entry = entries[0]
    assert field(entry, "kind") == "compiled"
    assert field(entry, "covers") == "R-QUX-001"
    assert field(entry, "result") == want, entry