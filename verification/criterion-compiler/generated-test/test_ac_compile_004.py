# hotdocs-criterion: sha256:2e0eca4b4c2cd55330381247a79f88f03aeb155c67fbf525541824ebab968928
"""AC-COMPILE-004: compiled test output carries the criterion's Covers: id
as traceable metadata, the comment line `# Covers: <id>` (R-COMPILE-004)."""

# Covers: R-COMPILE-004

import criterion_compiler


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _criterion():
    gherkin = (
        "Given a payload is 1\n"
        "Then value equals 1\n"
    )
    return criterion_compiler.ParsedCriterion(
        criterion_id="AC-FOO-003",
        covers="R-FOO-003",
        kind="compiled",
        gherkin=gherkin,
        file="specs/components/foo/acceptance/AC-FOO-003.md",
    )


def test_compiled_output_carries_covers_comment_line():
    outcome = criterion_compiler.compile_criterion(_criterion())

    status = field(outcome, "status")
    assert status == "compiled", "expected successful compile, got: " + repr(outcome)

    source = field(outcome, "source")
    assert isinstance(source, str) and source.strip()

    lines = [line.strip() for line in source.splitlines()]
    assert "# Covers: R-FOO-003" in lines, (
        "emitted test lacks the '# Covers: R-FOO-003' comment line:\n" + source
    )


def test_compiled_output_is_valid_python_with_covers_metadata():
    outcome = criterion_compiler.compile_criterion(_criterion())
    assert field(outcome, "status") == "compiled", repr(outcome)
    source = field(outcome, "source")

    # The emitted file must still be syntactically valid Python with the
    # metadata present, not only an opaque test name.
    compile(source, "test_ac_foo_003.py", "exec")
    assert "R-FOO-003" in source
    covers_lines = [
        line for line in source.splitlines()
        if line.strip().startswith("# Covers:")
    ]
    assert any(line.strip() == "# Covers: R-FOO-003" for line in covers_lines), source