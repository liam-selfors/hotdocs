# hotdocs-criterion: sha256:e1c4a678e90ea4e616c595246f6f9eb08a7b29ff1ed05f2dd56ea3490a58485c
import test_probe


SOURCE = "import slugify\nimport url_tools\n\ndef test_a():\n    assert url_tools.join(slugify.slugify('A')) == 'a'\n"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def test_both_names_resolve_imports_and_reach_stub():
    report = test_probe.probe(SOURCE, {}, ["slugify", "url_tools"])
    findings = field(report, "findings")
    assert field(report, "ok") is True, findings
    assert not [f for f in findings if field(f, "kind") == "unknown_import"], findings
    assert field(report, "tests_run") == 1, findings
    assert field(report, "tests_reached") == 1, findings


def test_single_name_reports_other_import_unknown():
    report = test_probe.probe(SOURCE, {}, "slugify")
    findings = field(report, "findings")
    assert field(report, "ok") is False, findings
    unknown = [f for f in findings if field(f, "kind") == "unknown_import"]
    assert len(unknown) == 1, findings
    finding = unknown[0]
    assert field(finding, "line") == 2, findings
    assert field(finding, "message") == "cannot import 'url_tools'", findings