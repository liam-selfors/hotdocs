# hotdocs-criterion: sha256:9921515212c79d9375e964d9730a151f4ea7631c6994e8dba718a38d21d8631b
import test_probe


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


FIRST_SOURCE = (
    "def test_filter(asset_runner):\n"
    "    run = asset_runner('static/app.js')\n"
    "    assert run('filterNodes', [[], 'gen']) == []\n"
)

SECOND_SOURCE = (
    "def test_lookup(asset_runner):\n"
    "    run = asset_runner('static/other.js')\n"
    "    assert callable(run)\n"
)


def test_calling_declared_asset_reaches_code_under_test():
    report = test_probe.probe(FIRST_SOURCE, {}, "app")
    assert field(report, "ok") is True
    assert field(report, "findings") == []
    assert field(report, "tests_run") == 1
    assert field(report, "tests_reached") == 1


def test_only_taking_runner_is_vacuous():
    report = test_probe.probe(SECOND_SOURCE, {}, "app")
    assert field(report, "ok") is True
    assert field(report, "tests_run") == 1
    assert field(report, "tests_reached") == 0
    findings = field(report, "findings")
    assert len(findings) == 1
    finding = findings[0]
    assert finding["kind"] == "vacuous"
    assert finding["severity"] == "warn"
    assert finding["message"] == (
        "test_lookup passed without reaching the code under test"
    )


def test_gen_prefixed_path_is_undeclared_with_assets_none():
    source = FIRST_SOURCE.replace("'static/app.js'", "'gen/app/static/app.js'")
    assert "'gen/app/static/app.js'" in source
    report = test_probe.probe(source, {}, "app")
    assert field(report, "ok") is False
    assert field(report, "tests_reached") == 0
    findings = field(report, "findings")
    assert len(findings) == 1
    finding = findings[0]
    assert finding["kind"] == "test_bug"
    message = finding["message"]
    assert message.startswith("test_filter: ")
    assert "HotdocsProbeUndeclaredAsset" in message
    assert "is not a declared asset path" in message


def test_path_not_in_declared_assets_is_test_bug():
    report = test_probe.probe(
        FIRST_SOURCE, {}, "app", assets=["static/other.js"]
    )
    assert field(report, "ok") is False
    findings = field(report, "findings")
    assert len(findings) == 1
    finding = findings[0]
    assert finding["kind"] == "test_bug"
    assert "'static/app.js' is not a declared asset path" in finding["message"]


def test_path_in_declared_assets_reaches():
    report = test_probe.probe(
        FIRST_SOURCE, {}, "app", assets=["static/app.js"]
    )
    assert field(report, "ok") is True
    assert field(report, "findings") == []
    assert field(report, "tests_reached") == 1