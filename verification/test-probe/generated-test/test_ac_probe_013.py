# hotdocs-criterion: sha256:ecbcb6b10f6aefb2a9f2de5ea041faf99b4c7616989b1b84df43461edde6d505
import test_probe


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def test_lone_surrogate_source_gives_one_syntax_error_and_returns():
    source = "x = '" + chr(0xD800) + "'\n"
    bundle = {"dependency_interfaces": {}, "fixtures": {}}

    report = test_probe.probe(source, bundle, "foo")

    assert field(report, "ok") is False
    assert field(report, "tests_run") == 0
    assert field(report, "tests_reached") == 0

    findings = field(report, "findings")
    assert isinstance(findings, list)
    assert len(findings) == 1
    finding = findings[0]
    assert field(finding, "kind") == "syntax_error"
    assert field(finding, "severity") == "error"
    assert field(finding, "line") == 1
    message = field(finding, "message")
    assert isinstance(message, str)
    assert message.startswith("UnicodeEncodeError: ")