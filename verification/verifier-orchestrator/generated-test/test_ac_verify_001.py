# hotdocs-criterion: sha256:329b162abf78bac278e885d493b051328822cc0f4fd52ba2f6a275149c5f23b5
"""AC-VERIFY-001: a compiled-kind criterion is dispatched to criterion-compiler,
its emitted test is executed against gen/<component>/, and its pass/fail
result is recorded in the report under that criterion's id."""

from pathlib import Path

import verifier_orchestrator


COMPONENT_ID = "comp-widget"
SLUG = "widget"
CRITERION_ID = "AC-WIDGET-001"
REQUIREMENT_ID = "R-WIDGET-001"


def field_of(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def compiled_test_source():
    return (
        "import widget\n"
        "\n"
        "\n"
        "def test_ac_widget_001():\n"
        "    assert widget.double(2) == 4\n"
    )


def compiler_source(log_path):
    return (
        "import json\n"
        "from dataclasses import dataclass, field\n"
        "from pathlib import Path\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "TEST_SOURCE = " + repr(compiled_test_source()) + "\n"
        "GATE_VERSION = 'criterion-compiler@1.0.0'\n"
        "\n"
        "\n"
        "def _log(line):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(line + '\\n')\n"
        "\n"
        "\n"
        "@dataclass\n"
        "class ParsedCriterion:\n"
        "    criterion_id: str\n"
        "    covers: str\n"
        "    kind: str\n"
        "    gherkin: str\n"
        "    file: str\n"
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
        "    outputs: list\n"
        "    gate_version: str\n"
        "    summary: dict\n"
        "\n"
        "\n"
        "def _get(value, name):\n"
        "    if isinstance(value, dict):\n"
        "        return value.get(name)\n"
        "    return getattr(value, name, None)\n"
        "\n"
        "\n"
        "def compile_criterion(criterion, surface=None):\n"
        "    _log('compile_criterion ' + str(_get(criterion, 'criterion_id')))\n"
        "    return {'status': 'compiled', 'source': TEST_SOURCE}\n"
        "\n"
        "\n"
        "def compile(component_id, repo_root, target='pytest', out_dir=None):\n"
        "    _log('compile ' + str(component_id))\n"
        "    root = Path(repo_root)\n"
        "    slug = component_id[5:] if component_id.startswith('comp-') else component_id\n"
        "    out = Path(out_dir) if out_dir is not None else root / 'verification' / slug / 'compiled'\n"
        "    if not out.is_absolute():\n"
        "        out = root / out\n"
        "    out.mkdir(parents=True, exist_ok=True)\n"
        "    target_file = out / 'test_ac_widget_001.py'\n"
        "    target_file.write_text(TEST_SOURCE, encoding='utf-8')\n"
        "    try:\n"
        "        rel = target_file.resolve().relative_to(root.resolve()).as_posix()\n"
        "    except ValueError:\n"
        "        rel = str(target_file)\n"
        "    outputs = [{\n"
        "        'criterion_id': " + repr(CRITERION_ID) + ",\n"
        "        'covers': " + repr(REQUIREMENT_ID) + ",\n"
        "        'status': 'compiled',\n"
        "        'file': rel,\n"
        "    }]\n"
        "    return CompileReport(\n"
        "        outputs=outputs,\n"
        "        gate_version=GATE_VERSION,\n"
        "        summary={'compiled': 1, 'errors': 0, 'skipped_non_compiled_kind': 0},\n"
        "    )\n"
    )


def build_fixture(repo_root, widget_body, log_path):
    write(
        repo_root / "specs" / "glossary.md",
        "# Glossary\n\n- **Widget** — a thing that doubles numbers.\n",
    )
    write(
        repo_root / "specs" / "product" / "widget.md",
        "---\n"
        "id: P-WIDGET\n"
        "title: Widget\n"
        "status: draft\n"
        "owners: [widget-team]\n"
        "---\n"
        "\n"
        "# Widget\n"
        "\n"
        "Doubling numbers.\n"
        "\n"
        "### CS-WIDGET-001\n"
        "\n"
        "Covers: P-WIDGET\n"
        "Kind: llm-judge\n"
        "\n"
        "```gherkin\n"
        "Given a number\n"
        "When it is doubled\n"
        "Then it is twice as large\n"
        "```\n",
    )
    comp = repo_root / "specs" / "components" / SLUG
    write(
        comp / "component.md",
        "---\n"
        "id: " + COMPONENT_ID + "\n"
        "title: Widget\n"
        "status: draft\n"
        "owners: [widget-team]\n"
        "depends_on: []\n"
        "realizes: [P-WIDGET]\n"
        "---\n"
        "\n"
        "# Widget\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Doubles numbers.\n",
    )
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(
        comp / "interface" / "library.md",
        "# Library\n\n```\ndouble(x)\n```\n\n`double` returns twice `x`.\n",
    )
    write(
        comp / "requirements" / (REQUIREMENT_ID + ".md"),
        "# " + REQUIREMENT_ID + "\n"
        "\n"
        "**" + REQUIREMENT_ID + "** — `double(x)` MUST return twice `x`.\n",
    )
    write(
        comp / "acceptance" / (CRITERION_ID + ".md"),
        "# " + CRITERION_ID + "\n"
        "\n"
        "Covers: " + REQUIREMENT_ID + "\n"
        "Kind: compiled\n"
        "\n"
        "```gherkin\n"
        "Given a n is 2\n"
        "When double is invoked with [n]\n"
        "Then result equals 4\n"
        "```\n",
    )
    write(repo_root / "gen" / SLUG / "widget.py", widget_body)
    write(
        repo_root / "pipeline" / "criterion-compiler" / "criterion_compiler.py",
        compiler_source(log_path),
    )


def run_case(tmp_path, widget_body):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "compiler_calls.log"
    build_fixture(repo_root, widget_body, log_path)

    report = verifier_orchestrator.verify(COMPONENT_ID, repo_root)

    assert log_path.is_file(), "the mock criterion-compiler was never invoked"
    lines = [ln for ln in log_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert lines, "the mock criterion-compiler was never invoked"
    assert any(
        ln == "compile " + COMPONENT_ID or ln == "compile_criterion " + CRITERION_ID
        for ln in lines
    ), "mock compiler was not invoked for the criterion: " + repr(lines)
    for ln in lines:
        if ln.startswith("compile_criterion "):
            assert ln == "compile_criterion " + CRITERION_ID, repr(lines)

    criteria = field_of(report, "criteria")
    matching = [c for c in criteria if field_of(c, "id") == CRITERION_ID]
    assert len(matching) == 1, "criterion missing from report: " + repr(criteria)
    entry = matching[0]
    assert field_of(entry, "kind") == "compiled"
    assert field_of(entry, "covers") == REQUIREMENT_ID
    return entry


def test_compiled_criterion_pass_is_recorded(tmp_path):
    entry = run_case(tmp_path, "def double(x):\n    return x * 2\n")
    assert field_of(entry, "result") == "pass", repr(entry)


def test_compiled_criterion_fail_is_recorded(tmp_path):
    entry = run_case(tmp_path, "def double(x):\n    return x * 3\n")
    assert field_of(entry, "result") == "fail", repr(entry)
    assert field_of(entry, "failure_origin") == "implementation", repr(entry)