# hotdocs-criterion: sha256:d583873b7ee4149f32c4e43e5a76489d1a68832bdf4c28711e7e9a3ed9c245ba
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


def _kinds(findings):
    return [field(f, "kind") for f in findings]


def test_fixture_import_resolves_when_fixtures_given():
    bundle = {"fixtures": {"helper": "def two():\n    return 2\n"}}
    report = test_probe.probe(SOURCE, bundle, "foo")
    findings = field(report, "findings")
    assert field(report, "ok") is True, findings
    assert "unknown_import" not in _kinds(findings), findings


def test_fixture_import_reported_when_fixtures_empty():
    bundle = {"fixtures": {}}
    report = test_probe.probe(SOURCE, bundle, "foo")
    findings = field(report, "findings")
    unknown = [f for f in findings if field(f, "kind") == "unknown_import"]
    assert unknown, findings
    assert any("hotdocs_fixtures" in field(f, "message") for f in unknown), unknown