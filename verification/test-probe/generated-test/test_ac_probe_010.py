# hotdocs-criterion: sha256:9dd78654dea2e388f27e3df8efacfdcc21947d8e30d276720900f1c81b5a4d29
import test_probe


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


TEST_SOURCE = (
    "def test_opens_page(browser):\n"
    "    browser.open(" + repr("x.html") + ")\n"
)


def test_declared_driver_fixture_reaches_code_under_test():
    report = test_probe.probe(TEST_SOURCE, {}, "slugify", drivers=["browser"])
    assert field(report, "ok") is True
    assert list(field(report, "findings")) == []
    assert field(report, "tests_reached") == 1


def test_undeclared_driver_fixture_is_test_bug():
    report = test_probe.probe(TEST_SOURCE, {}, "slugify")
    assert field(report, "ok") is False
    findings = list(field(report, "findings"))
    assert len(findings) == 1
    assert field(findings[0], "kind") == "test_bug"