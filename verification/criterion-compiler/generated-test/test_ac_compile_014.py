# hotdocs-criterion: sha256:2b9b20d2ea282a11d59df013c704d863c7d3f693b3cd3c35df48c31160f081cf
import ast

import criterion_compiler


MODULE_NAME = "widget_maker_ac_compile_014"
FUNCTION_NAME = "do_thing"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _criterion(criterion_id, gherkin):
    return criterion_compiler.ParsedCriterion(
        criterion_id=criterion_id,
        covers="R-WIDGET-001",
        kind="compiled",
        gherkin=gherkin,
        file="specs/components/widget-maker-ac-compile-014/acceptance/" + criterion_id + ".md",
    )


def _surface():
    return criterion_compiler.InterfaceSurface(
        functions={FUNCTION_NAME: ["text"]},
        types={},
        module_name=MODULE_NAME,
    )


def _imports_of_module(tree):
    """Return (top_level_count, nested_count, from_import_count) for MODULE_NAME."""
    top_level_nodes = set()
    top_level = 0
    for node in tree.body:
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == MODULE_NAME and alias.asname is None:
                    top_level += 1
                    top_level_nodes.add(id(node))
    nested = 0
    from_imports = 0
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            if id(node) in top_level_nodes:
                continue
            for alias in node.names:
                if alias.name == MODULE_NAME or alias.name.startswith(MODULE_NAME + "."):
                    nested += 1
        elif isinstance(node, ast.ImportFrom):
            if node.module is not None and (
                node.module == MODULE_NAME or node.module.startswith(MODULE_NAME + ".")
            ):
                from_imports += 1
    return top_level, nested, from_imports


def test_invoked_function_is_imported_once_and_qualified():
    gherkin = (
        'Given a payload is "hello"\n'
        "When " + FUNCTION_NAME + ' is invoked with {"text": payload}\n'
        "Then value equals 3\n"
    )
    outcome = criterion_compiler.compile_criterion(_criterion("AC-WIDGET-001", gherkin), _surface())

    assert field(outcome, "status") == "compiled", outcome
    source = field(outcome, "source")
    assert isinstance(source, str)

    tree = ast.parse(source)

    top_level, nested, from_imports = _imports_of_module(tree)
    assert top_level == 1, source
    assert nested == 0, source
    assert from_imports == 0, source

    import_lines = [line for line in source.splitlines() if line.strip() == "import " + MODULE_NAME]
    assert len(import_lines) == 1, source
    assert import_lines[0] == "import " + MODULE_NAME, source

    qualified_calls = 0
    for node in ast.walk(tree):
        if isinstance(node, ast.Name):
            assert node.id != FUNCTION_NAME, "bare reference to " + FUNCTION_NAME + " in:\n" + source
        if isinstance(node, ast.Call):
            func = node.func
            if isinstance(func, ast.Attribute) and func.attr == FUNCTION_NAME:
                assert isinstance(func.value, ast.Name), source
                assert func.value.id == MODULE_NAME, source
                qualified_calls += 1
    assert qualified_calls >= 1, source


def test_literal_only_steps_emit_no_target_import():
    gherkin = (
        'Given a payload is "hello"\n'
        "Then value equals 3\n"
    )
    outcome = criterion_compiler.compile_criterion(_criterion("AC-WIDGET-002", gherkin), _surface())

    assert field(outcome, "status") == "compiled", outcome
    source = field(outcome, "source")
    assert isinstance(source, str)

    tree = ast.parse(source)
    top_level, nested, from_imports = _imports_of_module(tree)
    assert top_level == 0, source
    assert nested == 0, source
    assert from_imports == 0, source
    assert ("import " + MODULE_NAME) not in source, source


def test_literal_only_steps_without_surface_emit_no_target_import():
    gherkin = (
        "Given a count is 2\n"
        "Then value equals 3\n"
    )
    outcome = criterion_compiler.compile_criterion(_criterion("AC-WIDGET-003", gherkin))

    assert field(outcome, "status") == "compiled", outcome
    source = field(outcome, "source")
    tree = ast.parse(source)
    top_level, nested, from_imports = _imports_of_module(tree)
    assert top_level == 0, source
    assert nested == 0, source
    assert from_imports == 0, source
    assert MODULE_NAME not in source, source