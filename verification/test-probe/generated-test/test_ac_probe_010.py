# hotdocs-criterion: sha256:d7d9aecb74aad651c50705001f6311dd0dfdc3ae058c80f616644ed28d35c60e
import test_probe


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


TEST_SOURCE = (
    "def test_opens_page(browser):\n"
    "    browser.open(" + repr("x.html") + ")\n"
)


def test_declared_driver_fixture_reaches_code_under_test():
    report = test_probe.probe(TEST_SOURCE, {}, "slugify", drivers=["browser"])

    findings = field(report, "findings")
    assert field(report, "ok") is True, findings
    assert findings == [], findings
    assert field(report, "tests_reached") == 1, findings


def test_undeclared_driver_fixture_is_test_bug():
    report = test_probe.probe(TEST_SOURCE, {}, "slugify")

    findings = field(report, "findings")
    assert field(report, "ok") is False, findings
    assert len(findings) == 1, findings
    assert field(findings[0], "kind") == "test_bug", findings