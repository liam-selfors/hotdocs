# hotdocs-criterion: sha256:f7f409cc6dc07f29e90296f649ac4097d8f8f34b51e0c2ccae0285f3636e10a3
import importlib.util
import io
import json
import sys
import tokenize

import criterion_compiler


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def load_module(path, module_name):
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


TARGET_MODULE = "ac_compile_007_target_mod"


def _string_literal_spans(source):
    """Return (start, end) character offsets of every Python string literal."""
    lines = source.splitlines(keepends=True)
    starts = [0]
    for line in lines:
        starts.append(starts[-1] + len(line))

    def offset(pos):
        row, col = pos
        return starts[row - 1] + col

    spans = []
    fstring_types = set()
    for name in ("FSTRING_START", "FSTRING_END"):
        if hasattr(tokenize, name):
            fstring_types.add(getattr(tokenize, name))
    fstring_start_type = getattr(tokenize, "FSTRING_START", None)
    fstring_end_type = getattr(tokenize, "FSTRING_END", None)
    fstring_stack = []
    for tok in tokenize.generate_tokens(io.StringIO(source).readline):
        if tok.type == tokenize.STRING:
            spans.append((offset(tok.start), offset(tok.end)))
        elif fstring_start_type is not None and tok.type == fstring_start_type:
            fstring_stack.append(offset(tok.start))
        elif fstring_end_type is not None and tok.type == fstring_end_type:
            if fstring_stack:
                spans.append((fstring_stack.pop(), offset(tok.end)))
    return spans


def _occurrences(text, needle):
    found = []
    i = text.find(needle)
    while i != -1:
        found.append(i)
        i = text.find(needle, i + 1)
    return found


def test_ac_compile_007_payload_is_never_executed(tmp_path, monkeypatch):
    marker = tmp_path / "marker"
    payload = "os.system('touch " + str(marker) + "')"
    assert not marker.exists()

    gherkin = (
        "Given a payload is " + json.dumps(payload) + "\n"
        "When run is invoked with payload\n"
        "Then value equals 0\n"
    )
    criterion = criterion_compiler.ParsedCriterion(
        criterion_id="AC-PAY-001",
        covers="R-PAY-001",
        kind="compiled",
        gherkin=gherkin,
        file="specs/components/pay/acceptance/AC-PAY-001.md",
    )
    surface = criterion_compiler.InterfaceSurface(
        functions={"run": ["payload"]},
        types={},
        module_name=TARGET_MODULE,
    )

    result = criterion_compiler.compile_criterion(criterion, surface)

    assert field(result, "status") == "compiled", result
    assert not marker.exists()

    source = field(result, "source")
    assert isinstance(source, str)

    occurrences = _occurrences(source, payload)
    # The Given binding and the When call's substituted argument.
    assert len(occurrences) >= 2, source

    spans = _string_literal_spans(source)
    for start in occurrences:
        end = start + len(payload)
        assert any(s <= start and end <= e for s, e in spans), (
            "payload occurrence at offset " + repr(start)
            + " is not inside a string literal:\n" + source
        )

    # Import the emitted file as a module, without running its test function.
    fake_dir = tmp_path / "fake_target"
    fake_dir.mkdir()
    (fake_dir / (TARGET_MODULE + ".py")).write_text(
        "def run(payload):\n"
        "    return {" + repr("value") + ": 0}\n"
    )
    monkeypatch.syspath_prepend(str(fake_dir))

    emitted = tmp_path / "test_emitted_ac_pay_001.py"
    emitted.write_text(source)
    emitted_name = "emitted_ac_compile_007_module"
    try:
        load_module(emitted, emitted_name)
        assert not marker.exists()
    finally:
        sys.modules.pop(emitted_name, None)
        sys.modules.pop(TARGET_MODULE, None)

    assert not marker.exists()