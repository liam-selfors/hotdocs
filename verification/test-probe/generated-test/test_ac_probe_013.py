# hotdocs-criterion: sha256:1cae08a4414d3d69c02b69b5c4abf80761b7d0b8d0018f5573d5f40244a7a882
import ast

import test_probe


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def test_ac_probe_013_lone_surrogate_source_is_syntax_error():
    source = "x = '" + chr(0xD800) + "'\n"

    # Precondition: the source really makes ast.parse raise UnicodeEncodeError.
    raised = None
    try:
        ast.parse(source)
    except UnicodeEncodeError as exc:
        raised = exc
    assert raised is not None, "ast.parse did not raise UnicodeEncodeError"

    bundle = {"dependency_interfaces": {}, "fixtures": {}}

    report = test_probe.probe(source, bundle, "foo")

    assert field(report, "ok") is False
    assert field(report, "tests_run") == 0

    findings = field(report, "findings")
    assert isinstance(findings, list)
    assert len(findings) == 1
    finding = findings[0]
    assert field(finding, "kind") == "syntax_error"
    assert field(finding, "line") == 1
    message = field(finding, "message")
    assert isinstance(message, str)
    assert message.startswith("UnicodeEncodeError: "), message