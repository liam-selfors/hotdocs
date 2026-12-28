# hotdocs-criterion: sha256:be6cd127fb74a249ae18a13ad22a286acd3bebfdeebefe7dfb569db4330f073e
"""AC-PROBE-012: a string literal on which ast.parse raises (a lone
surrogate, a null byte) is skipped without raising, while a parseable
fake module source in another literal is still checked."""

import test_probe


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _build_source():
    # Every backslash below is doubled so the test source text holds the
    # escapes themselves, and this file stays pure ASCII.
    lines = [
        "import foo",
        "",
        "",
        "def test_odd_strings():",
        "    assert isinstance(\"\\ud800\", str)",
        "    assert isinstance(\"a\\x00b\", str)",
        "    fake = \"def bar_get(a, b):\\n    return a\\n\"",
        "    assert isinstance(fake, str)",
        "",
    ]
    return "\n".join(lines)


def test_ac_probe_012_unparseable_literals_skipped_fake_still_checked():
    source = _build_source()
    assert all(ord(ch) < 128 for ch in source)
    assert "\\ud800" in source
    assert "\\x00" in source

    bundle = {"dependency_interfaces": {"comp-bar": "bar_get(key: str) -> str"}}

    report = test_probe.probe(source, bundle, "foo")

    findings = field(report, "findings")
    mismatches = [
        f for f in findings if field(f, "kind") == "fake_signature_mismatch"
    ]
    assert len(mismatches) == 1, findings
    message = field(mismatches[0], "message")
    assert "bar_get" in message
    assert message == (
        "bar_get takes 2 parameters; the interface of comp-bar gives 1"
    ), message
    assert field(mismatches[0], "severity") == "error"