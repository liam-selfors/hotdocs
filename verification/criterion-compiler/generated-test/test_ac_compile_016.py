# hotdocs-criterion: sha256:a7cef129bf069693b28d0a6ba7b29f21c14867f67f0b2203816832de875ee6f7
"""AC-COMPILE-016 (R-COMPILE-007): step literal arguments are parsed as
literal data, never evaluated as code; fixture references are substituted
at compile time with their bound literal; type construction resolves
against the interface surface and an undeclared field is a compile error."""

import json
import sys

import pytest

import criterion_compiler


MODULE_NAME = "widget"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def make_surface():
    return criterion_compiler.InterfaceSurface(
        functions={"make": ["value"]},
        types={"Thing": ["name", "size"]},
        module_name=MODULE_NAME,
    )


def make_criterion(gherkin):
    return criterion_compiler.ParsedCriterion(
        criterion_id="AC-WIDGET-001",
        covers="R-WIDGET-001",
        kind="compiled",
        gherkin=gherkin,
        file="specs/components/widget/acceptance/AC-WIDGET-001.md",
    )


def write_fake_widget(directory, log_path):
    src = (
        "import json\n"
        "import types\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def _log(record):\n"
        "    with open(LOG, 'a') as fh:\n"
        "        fh.write(json.dumps(record) + '\\n')\n"
        "\n"
        "def make(*args, **kwargs):\n"
        "    _log({'fn': 'make', 'args': list(args), 'kwargs': kwargs})\n"
        "    if args:\n"
        "        value = args[0]\n"
        "    else:\n"
        "        value = kwargs.get('value')\n"
        "    return types.SimpleNamespace(value=value)\n"
        "\n"
        "class Thing:\n"
        "    def __init__(self, name=None, size=None):\n"
        "        _log({'fn': 'Thing', 'name': name, 'size': size})\n"
        "        self.name = name\n"
        "        self.size = size\n"
    )
    (directory / (MODULE_NAME + ".py")).write_text(src)


def read_log(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text().splitlines() if line.strip()]


def run_emitted(source, fake_dir):
    """Execute the emitted test source against the fake widget module and
    run each test function it defines."""
    sys.path.insert(0, str(fake_dir))
    saved = sys.modules.pop(MODULE_NAME, None)
    try:
        ns = {"__name__": "compiled_ac_compile_016"}
        exec(compile(source, "<compiled AC-WIDGET-001>", "exec"), ns)
        tests = [
            obj
            for name, obj in ns.items()
            if name.startswith("test")
            and callable(obj)
            and getattr(obj, "__module__", None) == "compiled_ac_compile_016"
        ]
        assert tests, "emitted source defines no test function:\n" + source
        for fn in tests:
            fn()
    finally:
        sys.modules.pop(MODULE_NAME, None)
        if saved is not None:
            sys.modules[MODULE_NAME] = saved
        try:
            sys.path.remove(str(fake_dir))
        except ValueError:
            pass


CASES = [
    ("n", "3", 3, "3"),
    ("f", "2.5", 2.5, "2.5"),
    ("e", "1e3", 1000.0, "1000.0"),
    ("t", "true", True, "True"),
    ("b", "false", False, "False"),
    ("z", "null", None, "None"),
    ("s", '"say \\"hi\\""', 'say "hi"', '"say \\"hi\\""'),
    ("l", '[1, [2, 3], {"k": null}]', [1, [2, 3], {"k": None}], '[1, [2, 3], {"k": None}]'),
]


@pytest.mark.parametrize("name, literal, expected_value, expected_src", CASES,
                         ids=[c[0] for c in CASES])
def test_literal_fixture_is_substituted_as_literal(tmp_path, name, literal,
                                                   expected_value, expected_src):
    gherkin = (
        "Given a " + name + " is " + literal + "\n"
        "When make is invoked with [" + name + "]\n"
        "Then value equals " + literal + "\n"
    )
    out = criterion_compiler.compile_criterion(make_criterion(gherkin), make_surface())

    assert field(out, "status") == "compiled", out
    source = field(out, "source")

    # The emitted call holds the literal itself, written as Python source.
    assert "make(" + expected_src + ")" in source, source
    assert "make(" + name + ")" not in source, source

    # Running the emitted code passes exactly that value to make.
    fake_dir = tmp_path / "fake"
    fake_dir.mkdir()
    log_path = tmp_path / "calls.log"
    write_fake_widget(fake_dir, log_path)
    run_emitted(source, fake_dir)

    calls = [r for r in read_log(log_path) if r["fn"] == "make"]
    assert len(calls) >= 1, source
    call = calls[0]
    if call["args"]:
        passed = call["args"][0]
        assert len(call["args"]) == 1
    else:
        passed = call["kwargs"].get("value")
    assert passed == expected_value
    assert type(passed) is type(expected_value)


def test_type_construction_with_declared_fields(tmp_path):
    gherkin = 'Given a Thing with name: "a", size: 2\n'
    out = criterion_compiler.compile_criterion(make_criterion(gherkin), make_surface())

    assert field(out, "status") == "compiled", out
    source = field(out, "source")
    assert "Thing(" in source, source
    assert "name" in source and "size" in source, source

    fake_dir = tmp_path / "fake"
    fake_dir.mkdir()
    log_path = tmp_path / "calls.log"
    write_fake_widget(fake_dir, log_path)
    run_emitted(source, fake_dir)

    built = [r for r in read_log(log_path) if r["fn"] == "Thing"]
    assert len(built) >= 1, source
    assert built[0]["name"] == "a"
    assert built[0]["size"] == 2
    assert type(built[0]["size"]) is int


def test_type_construction_with_undeclared_field_fails():
    gherkin = 'Given a Thing with colour: "red"\n'
    out = criterion_compiler.compile_criterion(make_criterion(gherkin), make_surface())

    assert field(out, "status") == "error", out
    message = field(out, "message")
    assert "colour" in message, message
    assert message.startswith("line 1: "), message