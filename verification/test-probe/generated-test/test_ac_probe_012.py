# hotdocs-criterion: sha256:231be91131f0acf83d6708c19f5334258a862aa32d5402a993b6ae3a77e765f4
import test_probe


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _build_source():
    # Every escape below is doubled so that the probed source holds the
    # escape sequences themselves inside its own string literals, while this
    # file stays pure ASCII.
    lines = [
        "def test_strings():\n",
        "    assert isinstance(\"\\ud800\", str)\n",
        "    assert isinstance(\"a\\x00b\", str)\n",
        "    fake = \"def bar_get(a, b):\\n    return a\\n\"\n",
        "    assert isinstance(fake, str)\n",
    ]
    return "".join(lines)


def test_ac_probe_012_unparseable_literals_skipped_fake_still_checked():
    source = _build_source()
    # Sanity: the probed source is ASCII and itself parses as Python.
    assert source.isascii()
    compile(source, "test_probe_target.py", "exec")
    assert "\\ud800" in source
    assert "\\x00" in source

    bundle = {"dependency_interfaces": {"comp-bar": "bar_get(key: str) -> str"}}

    report = test_probe.probe(source, bundle, "foo")

    findings = field(report, "findings")
    mismatches = [
        f for f in findings
        if field(f, "kind") == "fake_signature_mismatch"
    ]
    assert len(mismatches) == 1, findings
    finding = mismatches[0]
    message = field(finding, "message")
    assert "bar_get" in message
    assert message == (
        "bar_get takes 2 parameters; the interface of comp-bar gives 1"
    )
    assert field(finding, "severity") == "error"