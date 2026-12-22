# hotdocs-criterion: sha256:c900681b2f0fdf48f99f257aca602673697735f917348d651ca440ef9b7a1639
import json
from pathlib import Path

import pytest

import verifier_orchestrator


COMPONENT_ID = "comp-widget"
SLUG = "widget"
CRITERION_ID = "AC-WIDGET-001"
REQUIREMENT_ID = "R-WIDGET-001"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def emitted_test_source(passing):
    expected = "ok" if passing else "nope"
    return (
        "import widget\n"
        "\n"
        "\n"
        "def test_ac_widget_001():\n"
        "    assert widget.widget_mark() == " + repr(expected) + "\n"
    )


def compiler_source(log_path, emitted_source):
    lines = [
        "import dataclasses",
        "from pathlib import Path",
        "",
        "GATE_VERSION = " + repr("criterion-compiler@1.0.0"),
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
        "    outputs: list = dataclasses.field(default_factory=list)",
        "    gate_version: str = GATE_VERSION",
        "    summary: dict = dataclasses.field(default_factory=dict)",
        "",
        "    def to_dict(self):",
        "        return dataclasses.asdict(self)",
        "",
        "",
        "def _log(line):",
        "    with open(LOG, 'a', encoding='utf-8') as fh:",
        "        fh.write(line + '\\n')",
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
        "def compile(component_id, repo_root, target='pytest', out_dir=None):",
        "    _log('compile ' + str(component_id) + ' ' + CRITERION_ID)",
        "    root = Path(repo_root)",
        "    cid = str(component_id)",
        "    slug = cid[5:] if cid.startswith('comp-') else cid",
        "    if out_dir is None:",
        "        out = root / 'verification' / slug / 'compiled'",
        "    else:",
        "        out = Path(out_dir)",
        "        if not out.is_absolute():",
        "            out = root / out",
        "    out.mkdir(parents=True, exist_ok=True)",
        "    path = out / 'test_ac_widget_001.py'",
        "    path.write_text(SOURCE, encoding='utf-8')",
        "    try:",
        "        rel = str(path.resolve().relative_to(root.resolve()))",
        "    except ValueError:",
        "        rel = str(path.resolve())",
        "    return CompileReport(",
        "        outputs=[{'criterion_id': CRITERION_ID, 'covers': COVERS,",
        "                  'status': 'compiled', 'file': rel}],",
        "        gate_version=GATE_VERSION,",
        "        summary={'compiled': 1, 'errors': 0, 'skipped_non_compiled_kind': 0},",
        "    )",
        "",
    ]
    return "\n".join(lines)


def assembler_source():
    lines = [
        "class PreconditionFailure(Exception):",
        "    pass",
        "",
        "",
        "def assemble_criterion(component_id, criterion_id, repo_root):",
        "    return {",
        "        'component_id': component_id,",
        "        'criterion_id': criterion_id,",
        "        'covers': " + repr(REQUIREMENT_ID) + ",",
        "        'criterion_text': 'Given a mark is \"ok\" When widget_mark is invoked with [] Then value equals \"ok\"',",
        "        'requirement_text': 'widget_mark MUST return ok.',",
        "        'interface': 'widget_mark() -> str',",
        "        'glossary': 'Glossary.',",
        "        'dependency_interfaces': {},",
        "        'testing': '',",
        "    }",
        "",
    ]
    return "\n".join(lines)


def probe_source():
    lines = [
        "class _ProbeReport:",
        "    def __init__(self):",
        "        self.ok = True",
        "        self.findings = []",
        "",
        "    def to_dict(self):",
        "        return {'ok': self.ok, 'findings': list(self.findings)}",
        "",
        "",
        "def probe(test_source, criterion_bundle, module_name, **kwargs):",
        "    return _ProbeReport()",
        "",
    ]
    return "\n".join(lines)


def build_fixture(repo_root, log_path, passing):
    specs = repo_root / "specs"
    write(specs / "glossary.md", "# Glossary\n\n- **Widget** — a test thing.\n")
    write(
        specs / "product" / "widget.md",
        "---\n"
        "id: P-WIDGET\n"
        "title: Widget capability\n"
        "status: draft\n"
        "owners: [test-team]\n"
        "---\n"
        "# Widget capability\n\n"
        "Users can read a widget mark.\n",
    )
    comp = specs / "components" / SLUG
    write(
        comp / "component.md",
        "---\n"
        "id: " + COMPONENT_ID + "\n"
        "title: Widget\n"
        "status: draft\n"
        "owners: [test-team]\n"
        "depends_on: []\n"
        "realizes: [P-WIDGET]\n"
        "---\n"
        "# Widget\n\n"
        "## Purpose\n\n"
        "Returns a fixed mark.\n",
    )
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(
        comp / "requirements" / (REQUIREMENT_ID + ".md"),
        "# " + REQUIREMENT_ID + "\n\n"
        "**" + REQUIREMENT_ID + "** — `widget_mark()` MUST return `\"ok\"`.\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n\n"
        "```\n"
        "widget_mark()\n"
        "```\n",
    )
    write(
        comp / "acceptance" / (CRITERION_ID + ".md"),
        "# " + CRITERION_ID + "\n\n"
        "Covers: " + REQUIREMENT_ID + "\n"
        "Kind: compiled\n\n"
        "```gherkin\n"
        "Given a mark is \"ok\"\n"
        "When widget_mark is invoked with []\n"
        "Then value equals \"ok\"\n"
        "```\n",
    )

    write(
        repo_root / "gen" / SLUG / "widget.py",
        "def widget_mark():\n"
        "    return \"ok\"\n",
    )

    write(
        repo_root / "pipeline" / "criterion-compiler" / "criterion_compiler.py",
        compiler_source(log_path, emitted_test_source(passing)),
    )
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(),
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source())


@pytest.mark.parametrize("passing, expected", [(True, "pass"), (False, "fail")])
def test_compiled_criterion_uses_compiler_and_reports_result(tmp_path, monkeypatch, passing, expected):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "compiler_calls.log"
    build_fixture(repo_root, log_path, passing)
    monkeypatch.chdir(repo_root)

    report = verifier_orchestrator.verify(COMPONENT_ID, repo_root)

    # The mock criterion-compiler was invoked for this criterion.
    assert log_path.is_file(), "mock criterion-compiler was never invoked"
    calls = [line for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert calls, "mock criterion-compiler was never invoked"
    assert any(CRITERION_ID in line or COMPONENT_ID in line for line in calls), calls

    # Its pass/fail result appears in the report under the criterion's id.
    criteria = field(report, "criteria")
    matching = [c for c in criteria if field(c, "id") == CRITERION_ID]
    assert len(matching) == 1, json.dumps(
        [{"id": field(c, "id"), "result": field(c, "result")} for c in criteria]
    )
    entry = matching[0]
    assert field(entry, "kind") == "compiled"
    assert field(entry, "covers") == REQUIREMENT_ID
    assert field(entry, "result") == expected, entry