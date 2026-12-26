# hotdocs-criterion: sha256:1575b1d182e8fbce08fca6dffc312b9415f9250cba6f3d7be9ca86d1a6af6744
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