# hotdocs-criterion: sha256:9a1f06fb317a7abad0188434cef4affb1ae38147922160dfddfe5ca31336e211
import test_probe


SOURCE = (
    "from hotdocs_fixtures.helper import two\n"
    "import foo\n"
    "\n"
    "def test_x():\n"
    "    assert two() == 2\n"
    "    foo.run()\n"
)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _findings(report):
    return list(field(report, "findings"))


def test_fixture_import_resolves_when_fixtures_given():
    bundle = {"fixtures": {"helper": "def two():\n    return 2\n"}}
    report = test_probe.probe(SOURCE, bundle, "foo")
    findings = _findings(report)
    kinds = [field(f, "kind") for f in findings]
    assert field(report, "ok") is True, findings
    assert "unknown_import" not in kinds, findings


def test_fixture_import_reported_when_fixtures_empty():
    bundle = {"fixtures": {}}
    report = test_probe.probe(SOURCE, bundle, "foo")
    findings = _findings(report)
    matching = [
        f for f in findings
        if field(f, "kind") == "unknown_import"
        and "hotdocs_fixtures" in field(f, "message")
    ]
    assert matching, findings