# hotdocs-criterion: sha256:b932aab617dd49e274dbca5b4d13ea58d1a55c6f0d9d296417a7aaec7d279eb9
import test_probe


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def lines(*parts):
    return "\n".join(parts) + "\n"


def kinds(findings):
    return [field(f, "kind") for f in findings]


def test_five_tests_classified():
    source = lines(
        "import pytest",
        "from slugify import slugify",
        "",
        "",
        "def test_reach():",
        "    assert slugify(\"A\") == \"a\"",
        "",
        "",
        "def test_guarded():",
        "    with pytest.raises(Exception):",
        "        slugify(\"\")",
        "",
        "",
        "def test_missing(no_such_fixture):",
        "    pass",
        "",
        "",
        "def test_constant():",
        "    assert 1 == 1",
        "",
        "",
        "def test_wrong():",
        "    assert int(\"x\") == 1",
    )
    report = test_probe.probe(source, {}, "slugify")
    assert field(report, "tests_run") == 5
    assert field(report, "tests_reached") == 2
    findings = field(report, "findings")
    assert len(findings) == 2, findings
    test_bugs = [f for f in findings if field(f, "kind") == "test_bug"]
    vacuous = [f for f in findings if field(f, "kind") == "vacuous"]
    assert len(test_bugs) == 1, findings
    assert len(vacuous) == 1, findings
    assert field(test_bugs[0], "message").startswith("test_missing: ")
    assert field(vacuous[0], "severity") == "warn"
    assert (
        field(vacuous[0], "message")
        == "test_constant passed without reaching the code under test"
    )
    assert field(report, "ok") is False


def test_fixture_reaching_stub_then_later_setup_failure_is_no_finding():
    source = lines(
        "import pytest",
        "from slugify import slugify",
        "",
        "",
        "@pytest.fixture",
        "def run():",
        "    return slugify(\"A\")",
        "",
        "",
        "def test_one(run):",
        "    assert run == \"a\"",
        "",
        "",
        "def test_two(run):",
        "    assert run == \"a\"",
    )
    report = test_probe.probe(source, {}, "slugify")
    assert field(report, "tests_run") == 2
    assert field(report, "tests_reached") == 1
    assert list(field(report, "findings")) == []
    assert field(report, "ok") is True


def test_assertion_setup_failure_without_earlier_reach_is_test_bug():
    source = lines(
        "import pytest",
        "",
        "",
        "@pytest.fixture",
        "def run():",
        "    raise AssertionError()",
        "",
        "",
        "def test_x(run):",
        "    pass",
    )
    report = test_probe.probe(source, {}, "slugify")
    findings = field(report, "findings")
    assert kinds(findings) == ["test_bug"], findings
    assert (
        field(findings[0], "message")
        == 'test_x: failed on setup with "AssertionError"'
    )


def test_timeout_gives_probe_timeout():
    source = lines(
        "import time",
        "",
        "",
        "def test_sleep():",
        "    time.sleep(30)",
    )
    report = test_probe.probe(source, {}, "slugify", timeout=2)
    findings = field(report, "findings")
    assert kinds(findings) == ["probe_timeout"], findings
    assert field(report, "ok") is False


def test_module_body_raising_gives_collection_error():
    source = lines(
        "raise RuntimeError(\"boom\")",
        "",
        "",
        "def test_x():",
        "    assert 1 == 1",
    )
    report = test_probe.probe(source, {}, "slugify")
    findings = field(report, "findings")
    assert kinds(findings) == ["collection_error"], findings
    assert field(report, "tests_run") == 0


def test_runtime_name_error_is_test_bug():
    source = lines(
        "def test_x():",
        "    eval(\"undefined_q\")",
    )
    report = test_probe.probe(source, {}, "slugify")
    findings = field(report, "findings")
    assert kinds(findings) == ["test_bug"], findings
    assert field(findings[0], "message").startswith("test_x: NameError")