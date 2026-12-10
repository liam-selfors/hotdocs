# hotdocs-criterion: sha256:a919e3a32fb92e853f52ef67c026a720735fc689f4346fcc294a1b0e5e293109
"""AC-COMPILE-012 (covers R-COMPILE-007): bare fixture references are
substituted as literals at compile time; expressions, field access and
unresolved identifiers are specific, located compile errors."""

import criterion_compiler


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _surface():
    return criterion_compiler.InterfaceSurface(
        functions={"make": ["a", "b"]},
        types={},
        module_name="target_mod",
    )


def _criterion(gherkin):
    return criterion_compiler.ParsedCriterion(
        criterion_id="AC-FAKE-001",
        covers="R-FAKE-001",
        kind="compiled",
        gherkin=gherkin,
        file="specs/components/fake/acceptance/AC-FAKE-001.md",
    )


def _compile(gherkin):
    return criterion_compiler.compile_criterion(_criterion(gherkin), _surface())


def test_bare_reference_substituted_in_whole_and_nested_positions():
    gherkin = (
        'Given a user_id is "u1"\n'
        'When make is invoked with [user_id, {"owner": user_id}]\n'
        "Then value equals 1\n"
    )
    out = _compile(gherkin)
    assert field(out, "status") == "compiled", out
    source = field(out, "source")
    call_lines = [line for line in source.splitlines() if "make(" in line]
    assert call_lines, source
    for line in call_lines:
        assert "user_id" not in line, line
        assert line.count('"u1"') >= 2, line
        assert '{"owner": "u1"}' in line, line
    assert any(line.strip() == 'user_id = "u1"' for line in source.splitlines()), source


def test_operator_on_bound_fixture_is_located_not_a_literal_error():
    gherkin = (
        'Given a user_id is "u1"\n'
        "When make is invoked with [user_id + 1]\n"
        "Then value equals 1\n"
    )
    out = _compile(gherkin)
    assert field(out, "status") == "error", out
    message = field(out, "message")
    assert message.startswith("line 2: "), message
    assert "user_id + 1" in message, message
    assert "is not a literal" in message, message


def test_field_access_on_bound_fixture_is_located_error():
    gherkin = (
        'Given a user_id is "u1"\n'
        "When make is invoked with [user_id.id]\n"
        "Then value equals 1\n"
    )
    out = _compile(gherkin)
    assert field(out, "status") == "error", out
    message = field(out, "message")
    assert message.startswith("line 2: "), message
    assert "user_id.id" in message, message
    assert "is not a literal" in message, message
    assert "field/index access" in message, message


def test_unbound_identifier_is_located_unresolved_reference_error():
    gherkin = (
        'Given a user_id is "u1"\n'
        "When make is invoked with [does_not_exist]\n"
        "Then value equals 1\n"
    )
    out = _compile(gherkin)
    assert field(out, "status") == "error", out
    message = field(out, "message")
    assert message.startswith("line 2: "), message
    assert "unresolved reference 'does_not_exist'" in message, message