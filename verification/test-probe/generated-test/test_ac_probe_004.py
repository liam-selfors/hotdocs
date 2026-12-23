# hotdocs-criterion: sha256:072c284be2bcc85aee7d01b9d5acc8feaadad9d436bfaaf04975839aaf1f85f7
"""AC-PROBE-004: probe compares each fake's parameter count with the
interface it stands in for (R-PROBE-004)."""

import test_probe


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


BUNDLE = {
    "dependency_interfaces": {
        "comp-bar": (
            "bar_get(key: str, default: dict[str, str]) -> str\n"
            "bar_put(*, key: str) -> None"
        )
    }
}


def _mismatches(report):
    return [
        f for f in field(report, "findings")
        if field(f, "kind") == "fake_signature_mismatch"
    ]


def _line_of(lines, text):
    return lines.index(text) + 1


def _top_level(bar_get_def):
    return [
        "import slugify as target",
        "",
        "",
        bar_get_def,
        '    return "v"',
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


def test_monkeypatch_installed_fakes_one_mismatch():
    lines = _top_level("def bar_get(key):") + [
        "def test_fakes(monkeypatch):",
        '    monkeypatch.setattr(target, "bar_get", alias)',
        '    monkeypatch.setattr(target, "bar_put", bar_put)',
        '    assert target.bar_get("k") == "v"',
        "",
    ]
    source = "\n".join(lines)
    def_line = _line_of(lines, "def bar_get(key):")

    report = test_probe.probe(source, BUNDLE, "slugify")

    found = _mismatches(report)
    assert len(found) == 1, field(report, "findings")
    assert field(found[0], "line") == def_line
    assert field(found[0], "message") == (
        "bar_get takes 1 parameters; the interface of comp-bar gives 2"
    )


def test_setattr_and_attribute_assignment_install_fakes():
    lines = _top_level("def bar_get(key):") + [
        "def test_fakes(monkeypatch):",
        '    setattr(target, "bar_get", alias)',
        "    target.bar_put = bar_put",
        '    monkeypatch.setattr(target, "other", other)',
        '    assert target.bar_get("k") == "v"',
        "",
    ]
    source = "\n".join(lines)
    def_line = _line_of(lines, "def bar_get(key):")

    report = test_probe.probe(source, BUNDLE, "slugify")

    found = _mismatches(report)
    assert len(found) == 1, field(report, "findings")
    assert field(found[0], "line") == def_line
    assert field(found[0], "message") == (
        "bar_get takes 1 parameters; the interface of comp-bar gives 2"
    )


def test_star_args_fake_satisfies_any_count():
    lines = _top_level("def bar_get(*args):") + [
        "def test_fakes(monkeypatch):",
        '    monkeypatch.setattr(target, "bar_get", alias)',
        '    monkeypatch.setattr(target, "bar_put", bar_put)',
        '    assert target.bar_get("k") == "v"',
        "",
    ]
    source = "\n".join(lines)

    report = test_probe.probe(source, BUNDLE, "slugify")

    assert _mismatches(report) == [], field(report, "findings")


def test_helper_installed_nowhere_is_not_a_fake():
    lines = [
        "import slugify as target",
        "",
        "",
        "def bar_get():",
        '    return "k"',
        "",
        "",
        "def test_uses_helper():",
        "    assert target.slugify(bar_get()) == bar_get()",
        "",
    ]
    source = "\n".join(lines)

    report = test_probe.probe(source, BUNDLE, "slugify")

    assert _mismatches(report) == [], field(report, "findings")


def test_string_literal_fake_and_bracketed_interface():
    bundle = {
        "dependency_interfaces": {
            "comp-bar": (
                "bar_get(a: int, /, b: dict[str, tuple[int, int]], *, c: str)"
                " -> str"
            )
        }
    }
    lines = [
        "import slugify as target",
        "",
        "",
        "def bar_get(a, b, *, c):",
        '    return "v"',
        "",
        "",
        "def test_fake(monkeypatch, tmp_path):",
        '    monkeypatch.setattr(target, "bar_get", bar_get)',
        '    source = """',
        "import json",
        "def bar_get(a, b):",
        "    return json.dumps([a, b])",
        '"""',
        '    (tmp_path / "comp_bar.py").write_text(source)',
        "    x = y = bar_get",
        "    assert x is y",
        "",
    ]
    assert lines[9].endswith('"""')
    assert lines[11] == "def bar_get(a, b):"
    source = "\n".join(lines)

    report = test_probe.probe(source, bundle, "slugify")

    found = _mismatches(report)
    assert len(found) == 1, field(report, "findings")
    assert field(found[0], "line") == 12
    assert field(found[0], "message") == (
        "bar_get takes 2 parameters; the interface of comp-bar gives 3"
    )