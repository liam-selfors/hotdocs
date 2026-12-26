# hotdocs-criterion: sha256:bc6616bf1e8374172a33bd9a579f15684fd7101511ea340c0fefc4a7c980e937
import test_probe


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _build_source():
    # Each escape is written with a doubled backslash here, so the probed
    # source holds the escape sequence itself and this file stays ASCII.
    lines = [
        "def test_values():",
        "    assert isinstance(\"\\ud800\", str)",
        "    assert isinstance(\"a\\x00b\", str)",
        "    fake = \"def bar_get(a, b):\\n    return a\\n\"",
        "    assert isinstance(fake, str)",
        "",
    ]
    return "\n".join(lines)


def test_ac_probe_012_unparseable_literals_skipped_fake_still_checked():
    source = _build_source()
    assert source.isascii()
    assert "\\ud800" in source
    assert "\\x00" in source
    assert "\x00" not in source

    bundle = {"dependency_interfaces": {"comp-bar": "bar_get(key: str) -> str"}}

    report = test_probe.probe(source, bundle, "foo")

    findings = field(report, "findings")
    mismatches = [f for f in findings if field(f, "kind") == "fake_signature_mismatch"]
    assert len(mismatches) == 1, findings
    message = field(mismatches[0], "message")
    assert "bar_get" in message
    assert message == "bar_get takes 2 parameters; the interface of comp-bar gives 1"