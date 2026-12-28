# hotdocs-criterion: sha256:de2840f3377a08d4ad6a9f06a2b4c9548f7f4edf73967edc01ad712a26c34dcc
import ast

import pytest

import test_probe


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def test_lone_surrogate_source_gives_one_syntax_error_finding():
    source = "x = '" + chr(0xD800) + "'\n"

    # Precondition: the source holds the lone surrogate itself, so
    # ast.parse raises UnicodeEncodeError rather than SyntaxError.
    assert chr(0xD800) in source
    with pytest.raises(UnicodeEncodeError):
        ast.parse(source)

    bundle = {"dependency_interfaces": {}, "fixtures": {}}

    report = test_probe.probe(source, bundle, "foo")

    assert field(report, "ok") is False
    assert field(report, "tests_run") == 0
    assert field(report, "tests_reached") == 0

    findings = field(report, "findings")
    assert isinstance(findings, list)
    assert len(findings) == 1, findings

    finding = findings[0]
    assert field(finding, "kind") == "syntax_error"
    assert field(finding, "severity") == "error"
    assert field(finding, "line") == 1
    message = field(finding, "message")
    assert isinstance(message, str)
    assert message.startswith("UnicodeEncodeError: "), message

    as_dict = report.to_dict()
    assert as_dict["ok"] is False
    assert as_dict["tests_run"] == 0
    assert len(as_dict["findings"]) == 1
    assert as_dict["findings"][0]["kind"] == "syntax_error"
    assert as_dict["findings"][0]["line"] == 1
    assert as_dict["findings"][0]["message"].startswith("UnicodeEncodeError: ")