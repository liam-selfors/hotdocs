# hotdocs-criterion: sha256:d320e110a5c48350840c4419da9f4b990ae2d91279ff1c4ff993f6144f2a93b0
import test_probe


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


TEST_SOURCE = (
    "def test_open_page(browser):\n"
    "    browser.open(" + repr("x.html") + ")\n"
)


def test_declared_driver_fixture_reaches_code_under_test():
    report = test_probe.probe(TEST_SOURCE, {}, "slugify", drivers=["browser"])
    assert field(report, "ok") is True, field(report, "findings")
    assert list(field(report, "findings")) == []
    assert field(report, "tests_reached") == 1


def test_undeclared_driver_fixture_is_test_bug():
    report = test_probe.probe(TEST_SOURCE, {}, "slugify")
    assert field(report, "ok") is False
    findings = list(field(report, "findings"))
    assert len(findings) == 1, findings
    assert field(findings[0], "kind") == "test_bug"