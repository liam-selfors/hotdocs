# hotdocs-criterion: sha256:aec53cae80540f39d946a5d75ed373aaee272d682cbcf19817915a40bf818013
import test_probe


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


SOURCE = (
    "from hotdocs_fixtures.helper import two\n"
    "import foo\n"
    "\n"
    "def test_x():\n"
    "    assert two() == 2\n"
    "    foo.run()\n"
)


def _kinds(report):
    return [field(f, "kind") for f in field(report, "findings")]


def test_fixture_import_resolves_when_fixtures_present():
    bundle = {"fixtures": {"helper": "def two():\n    return 2\n"}}
    report = test_probe.probe(SOURCE, bundle, "foo")
    findings = field(report, "findings")
    assert field(report, "ok") is True, findings
    assert "unknown_import" not in _kinds(report), findings


def test_fixture_import_reported_when_fixtures_empty():
    bundle = {"fixtures": {}}
    report = test_probe.probe(SOURCE, bundle, "foo")
    findings = field(report, "findings")
    matching = [
        f for f in findings
        if field(f, "kind") == "unknown_import"
        and "hotdocs_fixtures" in field(f, "message")
    ]
    assert matching, findings