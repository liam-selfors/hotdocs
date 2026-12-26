# hotdocs-criterion: sha256:83e847cc462fe3ab35c361ff5173611c6e9dfa8b95b6a87df9b6ae2f73742711
import test_probe


BUNDLE = {
    "dependency_interfaces": {
        "comp-bar": "bar_get(key: str, default: dict[str, str]) -> str\n"
        "bar_put(*, key: str) -> None"
    }
}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def mismatches(report):
    return [
        f for f in field(report, "findings")
        if field(f, "kind") == "fake_signature_mismatch"
    ]


def line_of(source, text):
    for number, line in enumerate(source.split("\n"), start=1):
        if line == text:
            return number
    raise AssertionError("line not found: " + repr(text))


def header(bar_get_def):
    return [
        "import slugify as target",
        "",
        "",
        bar_get_def,
        "    return 'v'",
        "",
        "",
        "def bar_put(key):",
        "    return None",
        "",
        "",
        "def other(a, b, c):",
        "    return None",
        "",
        "",
        "alias = bar_get",
        "",
        "",
    ]


def monkeypatch_install(bar_get_def):
    return "\n".join(header(bar_get_def) + [
        "def test_install(monkeypatch):",
        "    monkeypatch.setattr(target, 'bar_get', alias)",
        "    monkeypatch.setattr(target, 'bar_put', bar_put)",
        "    assert target.slugify('a b') == 'a-b'",
        "",
    ])


def other_install(bar_get_def):
    return "\n".join(header(bar_get_def) + [
        "def test_install(monkeypatch):",
        "    setattr(target, 'bar_get', alias)",
        "    target.bar_put = bar_put",
        "    monkeypatch.setattr(target, 'other', other)",
        "    assert target.slugify('a b') == 'a-b'",
        "",
    ])


def test_monkeypatch_installed_alias_mismatch():
    source = monkeypatch_install("def bar_get(key):")
    report = test_probe.probe(source, BUNDLE, "slugify")
    found = mismatches(report)
    assert len(found) == 1
    assert field(found[0], "line") == line_of(source, "def bar_get(key):")
    assert field(found[0], "message") == (
        "bar_get takes 1 parameters; the interface of comp-bar gives 2"
    )


def test_setattr_and_assignment_install_same_finding():
    first = monkeypatch_install("def bar_get(key):")
    second = other_install("def bar_get(key):")
    assert line_of(first, "def bar_get(key):") == line_of(second, "def bar_get(key):")
    found_first = mismatches(test_probe.probe(first, BUNDLE, "slugify"))
    found_second = mismatches(test_probe.probe(second, BUNDLE, "slugify"))
    assert len(found_second) == 1
    assert len(found_first) == 1
    for name in ("kind", "severity", "line", "message"):
        assert field(found_second[0], name) == field(found_first[0], name)
    assert field(found_second[0], "line") == line_of(second, "def bar_get(key):")
    assert field(found_second[0], "message") == (
        "bar_get takes 1 parameters; the interface of comp-bar gives 2"
    )


def test_star_args_fake_satisfies_any_count():
    source = monkeypatch_install("def bar_get(*args):")
    report = test_probe.probe(source, BUNDLE, "slugify")
    assert mismatches(report) == []


def test_helper_installed_nowhere_is_not_a_fake():
    source = "\n".join([
        "import slugify as target",
        "",
        "",
        "def bar_get():",
        "    return 'a b'",
        "",
        "",
        "def test_helper():",
        "    assert target.slugify(bar_get()) == 'a-b'",
        "",
    ])
    report = test_probe.probe(source, BUNDLE, "slugify")
    assert mismatches(report) == []


def test_fake_module_in_string_literal_checked():
    bundle = {
        "dependency_interfaces": {
            "comp-bar": "bar_get(a: int, /, b: dict[str, tuple[int, int]], *, c: str) -> str"
        }
    }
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
        'FAKE = """',
        "import json",
        "def bar_get(a, b):",
        "    return json.dumps([a, b])",
        '"""',
        "",
        "",
        "def test_install(monkeypatch):",
        "    monkeypatch.setattr(target, 'bar_get', bar_get)",
        "    assert target.slugify(FAKE) == y",
        "",
    ]
    source = "\n".join(lines)
    assert lines[9].startswith('FAKE = """')
    assert lines[11] == "def bar_get(a, b):"
    report = test_probe.probe(source, bundle, "slugify")
    found = mismatches(report)
    assert len(found) == 1
    assert field(found[0], "line") == 12
    assert field(found[0], "message") == (
        "bar_get takes 2 parameters; the interface of comp-bar gives 3"
    )