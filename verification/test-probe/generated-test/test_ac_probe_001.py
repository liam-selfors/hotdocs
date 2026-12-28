# hotdocs-criterion: sha256:41ecc89edecfc50f8a607e52ef18407054b194981e99d3ebf36ab53dfa86fa64
import test_probe


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def test_ac_probe_001_syntax_error_gives_one_finding_and_no_run():
    source = "def test_a(:\n    pass\n"

    report = test_probe.probe(source, {}, "slugify")

    assert field(report, "ok") is False

    findings = field(report, "findings")
    assert isinstance(findings, list)
    assert len(findings) == 1, findings

    finding = findings[0]
    assert field(finding, "kind") == "syntax_error"
    assert field(finding, "severity") == "error"
    assert field(finding, "line") == 1

    assert field(report, "tests_run") == 0
    assert field(report, "tests_reached") == 0

    as_dict = report.to_dict()
    assert as_dict["ok"] is False
    assert len(as_dict["findings"]) == 1
    assert as_dict["findings"][0]["kind"] == "syntax_error"
    assert as_dict["findings"][0]["severity"] == "error"
    assert as_dict["findings"][0]["line"] == 1
    assert as_dict["tests_run"] == 0
    assert as_dict["tests_reached"] == 0