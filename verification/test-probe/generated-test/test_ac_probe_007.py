# hotdocs-criterion: sha256:571ac5d446e82a7eb136ee5d9e7eaa25a2662a0cc39f4b36b9ffa1f367d7d9d0
import test_probe


SOURCE = (
    "import slugify\n"
    "import url_tools\n"
    "\n"
    "def test_a():\n"
    "    assert url_tools.join(slugify.slugify('A')) == 'a'\n"
)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _findings(report):
    return list(field(report, "findings"))


def test_both_names_resolve_and_stub_run_reaches():
    report = test_probe.probe(SOURCE, {}, ["slugify", "url_tools"])

    findings = _findings(report)
    unknown = [f for f in findings if field(f, "kind") == "unknown_import"]
    assert unknown == [], findings
    assert field(report, "ok") is True, findings
    assert field(report, "tests_run") == 1, findings
    assert field(report, "tests_reached") == 1, findings


def test_single_name_reports_other_module_as_unknown_import():
    report = test_probe.probe(SOURCE, {}, "slugify")

    findings = _findings(report)
    assert field(report, "ok") is False, findings
    unknown = [f for f in findings if field(f, "kind") == "unknown_import"]
    assert len(unknown) == 1, findings
    finding = unknown[0]
    assert field(finding, "line") == 2, finding
    assert field(finding, "message") == "cannot import 'url_tools'", finding