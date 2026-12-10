# hotdocs-criterion: sha256:2a4fd7e791f7daec677cd1e62882798e4fc2650bb7ab1ab938f5ead64a5d44fd
"""AC-COMPILE-013 (covers R-COMPILE-012).

compile_criterion's interface surface is optional:
- a literal-only criterion compiles with no surface, emitting exactly what
  it would emit against an empty InterfaceSurface;
- a criterion whose When step invokes a named function, compiled with no
  surface, is a located, specific compile error naming that function,
  never silently skipped.

Both criteria are parsed independently of any component's acceptance/
directory: they are built directly as ParsedCriterion values.
"""

import criterion_compiler


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _criterion(criterion_id, gherkin):
    return criterion_compiler.ParsedCriterion(
        criterion_id=criterion_id,
        covers="R-SCEN-001",
        kind="compiled",
        gherkin=gherkin,
        file="specs/capabilities/cap-demo/scenarios/" + criterion_id + ".md",
    )


LITERAL_ONLY_GHERKIN = "\n".join(
    [
        'Given a foo is "x"',
        "Given a count is 3",
        'Then status equals "ok"',
    ]
)

FUNCTION_GHERKIN = "\n".join(
    [
        'Given a payload is "hi"',
        'When do_frobnicate is invoked with {"text": payload}',
        'Then status equals "ok"',
    ]
)


def test_literal_only_criterion_compiles_without_surface_same_as_empty_surface():
    criterion = _criterion("SCEN-LIT-001", LITERAL_ONLY_GHERKIN)

    no_surface = criterion_compiler.compile_criterion(criterion)
    explicit_none = criterion_compiler.compile_criterion(criterion, None)
    empty_surface = criterion_compiler.compile_criterion(
        criterion, criterion_compiler.InterfaceSurface()
    )

    assert field(empty_surface, "status") == "compiled", empty_surface
    assert field(no_surface, "status") == "compiled", no_surface
    assert field(explicit_none, "status") == "compiled", explicit_none

    source = field(no_surface, "source")
    assert isinstance(source, str) and source.strip()
    assert source == field(empty_surface, "source")
    assert field(explicit_none, "source") == field(empty_surface, "source")


def test_function_step_without_surface_is_located_error_naming_function():
    criterion = _criterion("SCEN-FN-001", FUNCTION_GHERKIN)

    outcome = criterion_compiler.compile_criterion(criterion)

    assert field(outcome, "status") == "error", outcome
    message = field(outcome, "message")
    assert isinstance(message, str)
    # Located: the When step is line 2 of the criterion's gherkin.
    assert message.startswith("line 2: "), message
    # Specific: names the unresolved function.
    assert "do_frobnicate" in message, message


def test_function_step_with_explicit_none_surface_is_also_an_error():
    criterion = _criterion("SCEN-FN-002", FUNCTION_GHERKIN)

    outcome = criterion_compiler.compile_criterion(criterion, surface=None)

    assert field(outcome, "status") == "error", outcome
    message = field(outcome, "message")
    assert message.startswith("line 2: "), message
    assert "do_frobnicate" in message, message