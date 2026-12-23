# hotdocs-criterion: sha256:3bd0d29f4da6c3951682e39486d1b36b264c40c14b0b473f2f1031d4c532ea7c
import test_probe


INTERFACES_1 = {
    "comp-bar": "bar_get(key: str, default: dict[str, str]) -> str\nbar_put(*, key: str) -> None"
}

INTERFACES_5 = {
    "comp-bar": "bar_get(a: int, /, b: dict[str, tuple[int, int]], *, c: str) -> str"
}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def mismatches(report):
    findings = field(report, "findings")
    return [f for f in findings if field(f, "kind") == "fake_signature_mismatch"]


def top_level_defs():
    return [
        "import slugify as target",
        "",
        "",
        "def bar_get(key):",
        "    return 'v'",
        "",
        "",
        "def bar_put(key):",
        "    return None",
        "",
        "",
        "def other(a, b, c):",
        "    return a",
        "",
        "",
        "alias = bar_get",
        "",
        "",
    ]


def def_line(lines, prefix):
    for index, text in enumerate(lines):
        if text.startswith(prefix):
            return index + 1
    raise AssertionError("no line starts with " + repr(prefix))


def test_monkeypatch_installed_fake_with_wrong_arity_is_reported():
    lines = top_level_defs() + [
        "def test_uses_fakes(monkeypatch):",
        "    monkeypatch.setattr(target, \"bar_get\", alias)",
        "    monkeypatch.setattr(target, \"bar_put\", bar_put)",
        "    assert target.slugify('a b') == 'a-b'",
        "",
    ]
    source = "\n".join(lines)
    bundle = {"dependency_interfaces": dict(INTERFACES_1)}

    report = test_probe.probe(source, bundle, "slugify")

    found = mismatches(report)
    assert len(found) == 1, found
    finding = found[0]
    assert field(finding, "line") == def_line(lines, "def bar_get(")
    assert field(finding, "message") == (
        "bar_get takes 1 parameters; the interface of comp-bar gives 2"
    )
    assert field(finding, "severity") == "error"


def test_setattr_and_attribute_assignment_install_fakes_too():
    lines = top_level_defs() + [
        "def test_uses_fakes(monkeypatch):",
        "    setattr(target, \"bar_get\", alias)",
        "    target.bar_put = bar_put",
        "    monkeypatch.setattr(target, \"other\", other)",
        "    assert target.slugify('a b') == 'a-b'",
        "",
    ]
    source = "\n".join(lines)
    bundle = {"dependency_interfaces": dict(INTERFACES_1)}

    report = test_probe.probe(source, bundle, "slugify")

    found = mismatches(report)
    assert len(found) == 1, found
    finding = found[0]
    assert field(finding, "line") == def_line(lines, "def bar_get(")
    assert field(finding, "message") == (
        "bar_get takes 1 parameters; the interface of comp-bar gives 2"
    )


def test_star_args_fake_satisfies_any_count():
    lines = [
        "import slugify as target",
        "",
        "",
        "def bar_get(*args):",
        "    return 'v'",
        "",
        "",
        "def bar_put(key):",
        "    return None",
        "",
        "",
        "def other(a, b, c):",
        "    return a",
        "",
        "",
        "alias = bar_get",
        "",
        "",
        "def test_uses_fakes(monkeypatch):",
        "    monkeypatch.setattr(target, \"bar_get\", alias)",
        "    monkeypatch.setattr(target, \"bar_put\", bar_put)",
        "    assert target.slugify('a b') == 'a-b'",
        "",
    ]
    source = "\n".join(lines)
    bundle = {"dependency_interfaces": dict(INTERFACES_1)}

    report = test_probe.probe(source, bundle, "slugify")

    assert mismatches(report) == []


def test_helper_installed_nowhere_is_not_a_fake():
    lines = [
        "import slugify as target",
        "",
        "",
        "def bar_get():",
        "    return 'a b'",
        "",
        "",
        "def test_uses_helper():",
        "    assert target.slugify(bar_get()) == 'a-b'",
        "",
    ]
    source = "\n".join(lines)
    bundle = {"dependency_interfaces": dict(INTERFACES_1)}

    report = test_probe.probe(source, bundle, "slugify")

    assert mismatches(report) == []


def test_fake_module_in_string_literal_is_checked_and_bracket_commas_do_not_split():
    lines = [
        "import slugify as target",
        "",
        "",
        "def bar_get(a, b, *, c):",
        "    return 'v'",
        "",
        "",
        "x = y = bar_get",
        "",
        "FAKE_SOURCE = \"\"\"",
        "# a fake module of comp-bar",
        "def bar_get(a, b):",
        "    return 'v'",
        "\"\"\"",
        "",
        "",
        "def test_uses_fakes(monkeypatch):",
        "    monkeypatch.setattr(target, \"bar_get\", bar_get)",
        "    assert target.slugify('a b') == 'a-b'",
        "",
    ]
    assert lines[9].startswith("FAKE_SOURCE = \"\"\"")
    assert lines[11] == "def bar_get(a, b):"
    source = "\n".join(lines)
    bundle = {"dependency_interfaces": dict(INTERFACES_5)}

    report = test_probe.probe(source, bundle, "slugify")

    found = mismatches(report)
    assert len(found) == 1, found
    finding = found[0]
    assert field(finding, "line") == 12
    assert field(finding, "message") == (
        "bar_get takes 2 parameters; the interface of comp-bar gives 3"
    )