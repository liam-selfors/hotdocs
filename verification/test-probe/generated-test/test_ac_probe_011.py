# hotdocs-criterion: sha256:5d2f0ad0e220d3669565b5f717d9e6c7a3aef68d250c80a2c220489e8f63f417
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


def test_fixtures_present_import_resolves_and_fixture_runs():
    bundle = {
        "dependency_interfaces": {},
        "fixtures": {"helper": "def two():\n    return 2\n"},
    }
    report = test_probe.probe(SOURCE, bundle, "foo")

    findings = field(report, "findings")
    kinds = [field(f, "kind") for f in findings]

    assert field(report, "ok") is True, findings
    assert "unknown_import" not in kinds, findings
    # The fixture is called before the code under test is reached, so the
    # one test reaching the stub shows the fixture ran and returned 2.
    assert field(report, "tests_run") == 1, findings
    assert field(report, "tests_reached") == 1, findings


def test_fixtures_empty_reports_unknown_import():
    bundle = {"dependency_interfaces": {}, "fixtures": {}}
    report = test_probe.probe(SOURCE, bundle, "foo")

    findings = field(report, "findings")
    unknown = [f for f in findings if field(f, "kind") == "unknown_import"]

    assert unknown, findings
    assert any("hotdocs_fixtures" in field(f, "message") for f in unknown), findings
    assert field(report, "ok") is False