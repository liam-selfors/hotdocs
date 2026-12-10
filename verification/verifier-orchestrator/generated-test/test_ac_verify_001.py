# hotdocs-criterion: sha256:a607255a78de2a1211e1dc1ae38b27b230c1e4489b0fce5632f64022b37db586
import json
from pathlib import Path

import pytest

import verifier_orchestrator


COMPONENT_ID = "comp-widget-box"
SLUG = "widget-box"
MODULE_NAME = "widget_box"
CRITERION_ID = "AC-WB-001"
REQUIREMENT_ID = "R-WB-001"
CAPABILITY_ID = "P-WB"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def compiler_source(log_path, emitted_source):
    lines = [
        "import dataclasses",
        "from pathlib import Path",
        "",
        "GATE_VERSION = 'criterion-compiler@1.0.0'",
        "LOG = " + repr(str(log_path)),
        "SOURCE = " + repr(emitted_source),
        "CRITERION_ID = " + repr(CRITERION_ID),
        "COVERS = " + repr(REQUIREMENT_ID),
        "",
        "",
        "@dataclasses.dataclass",
        "class ParsedCriterion:",
        "    criterion_id: str = ''",
        "    covers: str = ''",
        "    kind: str = ''",
        "    gherkin: str = ''",
        "    file: str = ''",
        "",
        "",
        "@dataclasses.dataclass",
        "class InterfaceSurface:",
        "    functions: dict = dataclasses.field(default_factory=dict)",
        "    types: dict = dataclasses.field(default_factory=dict)",
        "    module_name: str = ''",
        "",
        "",
        "@dataclasses.dataclass",
        "class CompileReport:",
        "    outputs: list",
        "    gate_version: str",
        "    summary: dict",
        "",
        "",
        "def _log(line):",
        "    with open(LOG, 'a', encoding='utf-8') as fh:",
        "        fh.write(line + '\\n')",
        "",
        "",
        "def compile(component_id, repo_root, target='pytest', out_dir=None):",
        "    repo_root = Path(repo_root)",
        "    slug = component_id[len('comp-'):] if component_id.startswith('comp-') else component_id",
        "    out = Path(out_dir) if out_dir is not None else repo_root / 'verification' / slug / 'compiled'",
        "    out.mkdir(parents=True, exist_ok=True)",
        "    path = out / ('test_' + CRITERION_ID.lower().replace('-', '_') + '.py')",
        "    path.write_text(SOURCE, encoding='utf-8')",
        "    try:",
        "        rel = str(path.resolve().relative_to(repo_root.resolve()))",
        "    except ValueError:",
        "        rel = str(path.resolve())",
        "    _log('compile ' + str(component_id) + ' ' + CRITERION_ID)",
        "    return CompileReport(",
        "        outputs=[{'criterion_id': CRITERION_ID, 'covers': COVERS, 'status': 'compiled', 'file': rel}],",
        "        gate_version=GATE_VERSION,",
        "        summary={'compiled': 1, 'errors': 0, 'skipped_non_compiled_kind': 0},",
        "    )",
        "",
        "",
        "def compile_criterion(criterion, surface=None):",
        "    if isinstance(criterion, dict):",
        "        cid = criterion.get('criterion_id', '')",
        "    else:",
        "        cid = getattr(criterion, 'criterion_id', '')",
        "    _log('compile_criterion ' + str(cid))",
        "    return {'status': 'compiled', 'source': SOURCE}",
        "",
        "",
        "def main(argv=None):",
        "    return 0",
        "",
    ]
    return "\n".join(lines)


def assembler_source():
    lines = [
        "def assemble_criterion(component_id, criterion_id, repo_root):",
        "    return {",
        "        'component_id': component_id,",
        "        'criterion_id': criterion_id,",
        "        'covers': " + repr(REQUIREMENT_ID) + ",",
        "        'criterion_text': 'Given a seed is 1 When widget_value is invoked with [] Then result equals 1',",
        "        'requirement_text': 'widget_value MUST return 1.',",
        "        'interface': 'widget_value() -> int',",
        "        'glossary': '',",
        "        'dependency_interfaces': {},",
        "        'testing': '',",
        "    }",
        "",
    ]
    return "\n".join(lines)


def probe_source():
    lines = [
        "class _Report:",
        "    def __init__(self):",
        "        self.ok = True",
        "        self.findings = []",
        "",
        "    def to_dict(self):",
        "        return {'ok': self.ok, 'findings': list(self.findings)}",
        "",
        "",
        "def probe(test_source, criterion_bundle, module_name, **kwargs):",
        "    return _Report()",
        "",
    ]
    return "\n".join(lines)


def build_fixture(repo_root, log_path, emitted_source):
    comp = repo_root / "specs" / "components" / SLUG
    write(
        comp / "component.md",
        "---\n"
        "id: " + COMPONENT_ID + "\n"
        "title: Widget Box\n"
        "status: draft\n"
        "owners: [team-widget]\n"
        "depends_on: []\n"
        "realizes: [" + CAPABILITY_ID + "]\n"
        "---\n"
        "\n"
        "# Widget Box\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Returns a widget value.\n",
    )
    write(
        comp / "requirements" / (REQUIREMENT_ID + ".md"),
        "# " + REQUIREMENT_ID + "\n"
        "\n"
        "**" + REQUIREMENT_ID + "** - `widget_value()` MUST return `1`.\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n"
        "\n"
        "```\n"
        "widget_value() -> int\n"
        "```\n",
    )
    write(
        comp / "acceptance" / (CRITERION_ID + ".md"),
        "# " + CRITERION_ID + "\n"
        "\n"
        "Covers: " + REQUIREMENT_ID + "\n"
        "Kind: compiled\n"
        "\n"
        "```gherkin\n"
        "Given a seed is 1\n"
        "When widget_value is invoked with []\n"
        "Then result equals 1\n"
        "```\n",
    )
    write(
        repo_root / "specs" / "product" / (CAPABILITY_ID + ".md"),
        "---\n"
        "id: " + CAPABILITY_ID + "\n"
        "title: Widget capability\n"
        "status: draft\n"
        "owners: [team-widget]\n"
        "---\n"
        "\n"
        "# Widget capability\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n")
    # Code under test: no mutation site.
    write(repo_root / "gen" / SLUG / (MODULE_NAME + ".py"), "# widget box\n")
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(),
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source())
    write(
        repo_root / "pipeline" / "criterion-compiler" / "criterion_compiler.py",
        compiler_source(log_path, emitted_source),
    )


PASSING_SOURCE = "def test_emitted_passes():\n    assert 1 == 1\n"
FAILING_SOURCE = "def test_emitted_fails():\n    assert 1 == 2\n"


@pytest.mark.parametrize(
    "emitted_source, expected",
    [(PASSING_SOURCE, "pass"), (FAILING_SOURCE, "fail")],
)
def test_compiled_criterion_dispatched_to_mock_compiler(tmp_path, emitted_source, expected):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "compiler_calls.log"
    build_fixture(repo_root, log_path, emitted_source)

    report = verifier_orchestrator.verify(COMPONENT_ID, repo_root)

    # The mock compiler was invoked for that criterion.
    assert log_path.is_file(), "mock criterion-compiler was never invoked"
    calls = [line for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert calls, "mock criterion-compiler was never invoked"
    assert any(CRITERION_ID in line or COMPONENT_ID in line for line in calls), calls

    # Its pass/fail result appears in the report under that criterion's id.
    criteria = field(report, "criteria")
    matching = [c for c in criteria if field(c, "id") == CRITERION_ID]
    assert len(matching) == 1, json.dumps([str(c) for c in criteria])
    entry = matching[0]
    assert field(entry, "kind") == "compiled"
    assert field(entry, "result") == expected