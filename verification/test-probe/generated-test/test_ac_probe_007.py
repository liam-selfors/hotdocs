# hotdocs-criterion: sha256:aa01992640415de64db93b06923b483d9c2c4e9c17cd399ed9f73b7e84ba9b57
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


def test_every_name_of_a_module_name_list_resolves():
    report = test_probe.probe(SOURCE, {}, ["slugify", "url_tools"])
    findings = _findings(report)
    assert field(report, "ok") is True, findings
    assert not [f for f in findings if field(f, "kind") == "unknown_import"], findings
    assert field(report, "tests_run") == 1, findings
    assert field(report, "tests_reached") == 1, findings


def test_a_string_module_name_is_one_name():
    report = test_probe.probe(SOURCE, {}, "slugify")
    findings = _findings(report)
    assert field(report, "ok") is False, findings
    unknown = [f for f in findings if field(f, "kind") == "unknown_import"]
    assert len(unknown) == 1, findings
    assert field(unknown[0], "line") == 2, findings
    assert field(unknown[0], "message") == "cannot import 'url_tools'", findings