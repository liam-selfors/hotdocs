# hotdocs-criterion: sha256:15f00e7ff0afdb35dcfe9ea5247fbf818079d6b79add7a69dbe88c43a6d9dab4
import importlib.util
import sys
from pathlib import Path

import verifier_orchestrator


COMPONENT_ID = "comp-qux"
SLUG = "qux"
CRITERION_ID = "AC-QUX-001"
REQUIREMENT_ID = "R-QUX-001"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


EMITTED_TEST_SOURCE = (
    "import qux\n"
    "\n"
    "\n"
    "def test_answer_is_forty_two():\n"
    "    assert qux.answer() == 42\n"
)


COMPILER_STATIC = '''
from dataclasses import dataclass, field as _dc_field
from pathlib import Path

GATE_VERSION = "criterion-compiler@1.0.0"


@dataclass
class ParsedCriterion:
    criterion_id: str = ""
    covers: str = ""
    kind: str = ""
    gherkin: str = ""
    file: str = ""


@dataclass
class InterfaceSurface:
    functions: dict = _dc_field(default_factory=dict)
    types: dict = _dc_field(default_factory=dict)
    module_name: str = ""


@dataclass
class CompileReport:
    outputs: list
    gate_version: str
    summary: dict


def _log(line):
    with open(LOG_PATH, "a", encoding="utf-8") as handle:
        handle.write(line + "\\n")


def _get(value, name):
    if isinstance(value, dict):
        return value.get(name)
    return getattr(value, name, None)


def compile_criterion(criterion, surface=None):
    _log("compile_criterion " + str(_get(criterion, "criterion_id")))
    return {"status": "compiled", "source": EMITTED_SOURCE}


def compile(component_id, repo_root, target="pytest", out_dir=None):
    repo_root = Path(repo_root)
    slug = component_id[len("comp-"):] if component_id.startswith("comp-") else component_id
    if out_dir is None:
        out = repo_root / "verification" / slug / "compiled"
    else:
        out = Path(out_dir)
        if not out.is_absolute():
            out = repo_root / out
    out.mkdir(parents=True, exist_ok=True)
    path = out / ("test_" + CRITERION_ID.lower().replace("-", "_") + ".py")
    path.write_text(EMITTED_SOURCE, encoding="utf-8")
    _log("compile " + CRITERION_ID)
    try:
        rel = str(path.resolve().relative_to(repo_root.resolve()))
    except ValueError:
        rel = str(path.resolve())
    outputs = [{
        "criterion_id": CRITERION_ID,
        "covers": COVERS,
        "status": "compiled",
        "file": rel,
    }]
    return CompileReport(
        outputs=outputs,
        gate_version=GATE_VERSION,
        summary={"compiled": 1, "errors": 0, "skipped_non_compiled_kind": 0},
    )
'''


def compiler_source(log_path):
    return (
        "LOG_PATH = " + repr(str(log_path)) + "\n"
        + "EMITTED_SOURCE = " + repr(EMITTED_TEST_SOURCE) + "\n"
        + "CRITERION_ID = " + repr(CRITERION_ID) + "\n"
        + "COVERS = " + repr(REQUIREMENT_ID) + "\n"
        + COMPILER_STATIC
    )


CRITERION_TEXT = (
    "# AC-QUX-001\n"
    "\n"
    "Covers: R-QUX-001\n"
    "Kind: compiled\n"
    "\n"
    "```gherkin\n"
    "Given a seed is 1\n"
    "When answer is invoked with []\n"
    "Then real equals 42\n"
    "```\n"
)

REQUIREMENT_TEXT = (
    "# R-QUX-001\n"
    "\n"
    "**R-QUX-001** \u2014 `answer()` MUST return 42.\n"
)

INTERFACE_TEXT = (
    "# Library\n"
    "\n"
    "```\n"
    "answer() -> int\n"
    "```\n"
)


def assembler_source():
    return (
        "CRITERION_TEXT = " + repr(CRITERION_TEXT) + "\n"
        + "REQUIREMENT_TEXT = " + repr(REQUIREMENT_TEXT) + "\n"
        + "INTERFACE_TEXT = " + repr(INTERFACE_TEXT) + "\n"
        + "\n"
        + "\n"
        + "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        + "    return {\n"
        + "        'component_id': component_id,\n"
        + "        'criterion_id': criterion_id,\n"
        + "        'covers': " + repr(REQUIREMENT_ID) + ",\n"
        + "        'criterion_text': CRITERION_TEXT,\n"
        + "        'requirement_text': REQUIREMENT_TEXT,\n"
        + "        'interface': INTERFACE_TEXT,\n"
        + "        'glossary': '',\n"
        + "        'dependency_interfaces': {},\n"
        + "        'testing': '',\n"
        + "        'fixtures': {},\n"
        + "    }\n"
    )


PROBE_SOURCE = (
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


def build_fixture(repo_root, answer_value):
    comp = repo_root / "specs" / "components" / SLUG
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
        "Returns a fixed answer.\n",
    )
    write(comp / "requirements" / (REQUIREMENT_ID + ".md"), REQUIREMENT_TEXT)
    write(comp / "acceptance" / (CRITERION_ID + ".md"), CRITERION_TEXT)
    write(comp / "interface" / "library.md", INTERFACE_TEXT)
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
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
        "Qux answers.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\nNothing here.\n")

    write(
        repo_root / "gen" / SLUG / "qux.py",
        "def answer():\n"
        "    return " + repr(answer_value) + "\n",
    )

    log_path = repo_root / "compiler_calls.log"
    write(
        repo_root / "pipeline" / "criterion-compiler" / "criterion_compiler.py",
        compiler_source(log_path),
    )
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(),
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", PROBE_SOURCE)
    return log_path


def run_case(tmp_path, answer_value):
    repo_root = (tmp_path / "repo").resolve()
    repo_root.mkdir()
    log_path = build_fixture(repo_root, answer_value)

    report = verifier_orchestrator.verify(COMPONENT_ID, repo_root)

    assert log_path.is_file(), "the mock criterion-compiler was never invoked"
    calls = [line for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert calls, "the mock criterion-compiler was never invoked"
    assert any(CRITERION_ID in line for line in calls), calls

    criteria = field(report, "criteria")
    entries = [c for c in criteria if field(c, "id") == CRITERION_ID]
    assert len(entries) == 1, criteria
    entry = entries[0]
    assert field(entry, "kind") == "compiled"
    assert field(entry, "covers") == REQUIREMENT_ID
    return entry


def test_compiled_criterion_passing_result_reported_under_its_id(tmp_path):
    entry = run_case(tmp_path, 42)
    assert field(entry, "result") == "pass", entry


def test_compiled_criterion_failing_result_reported_under_its_id(tmp_path):
    entry = run_case(tmp_path, 41)
    assert field(entry, "result") == "fail", entry