"""Criterion Compiler: deterministic Given/When/Then -> pytest compilation.

Model-free. Two phases: parse+bind (target-independent) and emit (pytest).
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

GATE_VERSION = "criterion-compiler@1.0.0"

_IDENT = r"[A-Za-z_][A-Za-z0-9_]*"
_IDENT_RE = re.compile(_IDENT)
_NUMBER_RE = re.compile(r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?")
_CONSTANTS = {"true": True, "false": False, "null": None}
_DECODER = json.JSONDecoder()

_STEP_START = re.compile(r"\s*(Given|When|Then) ")
_GIVEN_FIXTURE = re.compile(rf"a\s+({_IDENT})\s+is\s+(.+)")
_GIVEN_TYPE = re.compile(r"a\s+([A-Z][A-Za-z0-9_]*)\s+with\s+(.+)")
_WHEN_CALL = re.compile(rf"({_IDENT}(?:\.{_IDENT})*)\s+is\s+invoked\s+with\s+(.+)")
_WHEN_HTTP = re.compile(r"the\s+client\s+calls\s+([A-Z]+)\s+(\S+)\s+with\s+(.+)")
_THEN_FINDING = re.compile(
    r"the\s+(.+?)\s+contains\s+a\s+([A-Za-z]+)-severity\s+finding\s+for\s+rule\s+(\S+)"
)
_THEN_EQUALS = re.compile(rf"({_IDENT}(?:\.{_IDENT}|\[-?[0-9]+\])*)\s+equals\s+(.+)")
_FIELD_RE = re.compile(rf"\s*({_IDENT})\s*:")
_SIGNATURE_RE = re.compile(r"([A-Za-z_][A-Za-z0-9_.]*)\(")
_TYPE_HEADING_RE = re.compile(rf"# `({_IDENT})`\s*")
_LINE_PREFIX_RE = re.compile(r"line (\d+): ")


@dataclass
class ParsedCriterion:
    criterion_id: str
    covers: str
    kind: str
    gherkin: str
    file: str


@dataclass
class InterfaceSurface:
    functions: dict = field(default_factory=dict)
    types: dict = field(default_factory=dict)
    module_name: str = ""


@dataclass
class CompileReport:
    outputs: list
    gate_version: str
    summary: dict


class _CompileError(Exception):
    def __init__(self, line: int, detail: str):
        super().__init__(f"line {line}: {detail}")


class _LiteralError(Exception):
    def __init__(self, detail: str):
        super().__init__(detail)
        self.detail = detail


class _Ref:
    """A reference to a value bound by an earlier `a <Type> with ...` step."""

    def __init__(self, name: str):
        self.name = name


# ---------------------------------------------------------------------------
# Literal parsing (never evaluation)
# ---------------------------------------------------------------------------


class _LiteralParser:
    def __init__(self, text: str, bindings: dict):
        self.text = text
        self.bindings = bindings

    def _ws(self, i: int) -> int:
        while i < len(self.text) and self.text[i] in " \t\r\n":
            i += 1
        return i

    def _whole(self) -> _LiteralError:
        return _LiteralError(f"'{self.text.strip()}' is not a literal")

    def _region(self, start: int, stops: str) -> str:
        text = self.text
        n = len(text)
        depth = 0
        i = start
        while i < n:
            c = text[i]
            if depth == 0 and c in stops:
                break
            if c == '"':
                i += 1
                while i < n and text[i] != '"':
                    i += 2 if text[i] == "\\" else 1
            elif c in "([{":
                depth += 1
            elif c in ")]}":
                depth -= 1
            i += 1
        return text[start:i].strip()

    def parse(self):
        value, _ = self.value(0, "")
        return value

    def value(self, i: int, stops: str):
        text = self.text
        i = self._ws(i)
        start = i
        c = text[i] if i < len(text) else ""
        name = None
        if c == "{":
            val, i = self._object(i + 1)
        elif c == "[":
            val, i = self._array(i + 1)
        elif c == '"':
            try:
                val, i = _DECODER.raw_decode(text, i)
            except ValueError:
                raise self._whole()
        else:
            m = _NUMBER_RE.match(text, i)
            if m:
                val = json.loads(m.group())
                i = m.end()
            else:
                m = _IDENT_RE.match(text, i)
                if m is None:
                    raise _LiteralError(f"'{self._region(start, stops)}' is not a literal")
                i = m.end()
                if m.group() in _CONSTANTS:
                    val = _CONSTANTS[m.group()]
                else:
                    name = m.group()
                    val = None
        j = self._ws(i)
        if j < len(text) and text[j] not in stops:
            quoted = self._region(start, stops)
            if name is not None and text[j] in ".[":
                raise _LiteralError(f"'{quoted}' is not a literal (field/index access)")
            raise _LiteralError(f"'{quoted}' is not a literal")
        if name is not None:
            if name not in self.bindings:
                raise _LiteralError(f"unresolved reference '{name}'")
            val = self.bindings[name]
        return val, j

    def _object(self, i: int):
        text = self.text
        result = {}
        i = self._ws(i)
        if i < len(text) and text[i] == "}":
            return result, i + 1
        while True:
            i = self._ws(i)
            if i >= len(text) or text[i] != '"':
                raise self._whole()
            try:
                key, i = _DECODER.raw_decode(text, i)
            except ValueError:
                raise self._whole()
            i = self._ws(i)
            if i >= len(text) or text[i] != ":":
                raise self._whole()
            val, i = self.value(i + 1, ",}")
            result[key] = val
            if i >= len(text):
                raise self._whole()
            if text[i] == "}":
                return result, i + 1
            i += 1

    def _array(self, i: int):
        text = self.text
        items = []
        i = self._ws(i)
        if i < len(text) and text[i] == "]":
            return items, i + 1
        while True:
            val, i = self.value(i, ",]")
            items.append(val)
            if i >= len(text):
                raise self._whole()
            if text[i] == "]":
                return items, i + 1
            i += 1


def _parse_fields(text: str, bindings: dict):
    """Parse `<field>: <literal>[, <field>: <literal>]*`; None if malformed."""
    parser = _LiteralParser(text, bindings)
    fields = []
    i = 0
    while True:
        m = _FIELD_RE.match(text, i)
        if m is None:
            return None
        val, i = parser.value(m.end(), ",")
        fields.append((m.group(1), val))
        if i >= len(text):
            return fields
        i += 1


# ---------------------------------------------------------------------------
# Phase 1: parse + bind (target-independent)
# ---------------------------------------------------------------------------


@dataclass
class _Bound:
    criterion_id: str
    covers: str
    module_name: str
    needs_module: bool
    steps: list


def _split_steps(gherkin: str) -> list:
    steps = []
    current = None
    for number, raw in enumerate(gherkin.split("\n"), 1):
        if not raw.strip():
            current = None
            continue
        m = _STEP_START.match(raw)
        if m:
            current = [number, m.group(1), raw[m.end():].strip()]
            steps.append(current)
        elif current is None:
            current = [number, None, raw.strip()]
            steps.append(current)
        else:
            current[2] = (current[2] + " " + raw.strip()).strip()
    return steps


def _snake(name: str) -> str:
    s = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1_\2", name)
    return re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", s).lower()


def _bind(criterion: ParsedCriterion, surface: InterfaceSurface | None) -> _Bound:
    functions = surface.functions if surface is not None else {}
    types = surface.types if surface is not None else {}
    module_name = surface.module_name if surface is not None else ""
    bindings: dict = {}
    steps: list = []
    needs_module = False
    for line, keyword, body in _split_steps(criterion.gherkin):
        written = f"{keyword} {body}" if keyword else body
        unmatched = _CompileError(line, f"step '{written}' does not match any recognized template")
        try:
            if keyword == "Given":
                m = _GIVEN_FIXTURE.fullmatch(body)
                if m:
                    val = _LiteralParser(m.group(2), bindings).parse()
                    bindings[m.group(1)] = val
                    steps.append(("bind", m.group(1), val))
                    continue
                m = _GIVEN_TYPE.fullmatch(body)
                if m:
                    type_name = m.group(1)
                    if type_name not in types:
                        raise _CompileError(line, f"'{type_name}' does not resolve")
                    fields = _parse_fields(m.group(2), bindings)
                    if fields is None:
                        raise unmatched
                    for field_name, _ in fields:
                        if field_name not in types[type_name]:
                            raise _CompileError(line, f"'{field_name}' does not resolve")
                    var = _snake(type_name)
                    bindings[var] = _Ref(var)
                    steps.append(("construct", var, type_name, fields))
                    needs_module = True
                    continue
            elif keyword == "When":
                m = _WHEN_CALL.fullmatch(body)
                if m:
                    name = m.group(1)
                    if name not in functions:
                        raise _CompileError(line, f"'{name}' does not resolve")
                    val = _LiteralParser(m.group(2), bindings).parse()
                    if isinstance(val, dict):
                        for key in val:
                            if key not in functions[name]:
                                raise _CompileError(line, f"'{key}' does not resolve")
                        steps.append(("call", name, "kw", val))
                    elif isinstance(val, list):
                        steps.append(("call", name, "pos", val))
                    else:
                        steps.append(("call", name, "pos", [val]))
                    needs_module = True
                    continue
                m = _WHEN_HTTP.fullmatch(body)
                if m:
                    endpoint = f"{m.group(1)} {m.group(2)}"
                    if endpoint not in functions:
                        raise _CompileError(line, f"'{endpoint}' does not resolve")
                    val = _LiteralParser(m.group(3), bindings).parse()
                    steps.append(("http", m.group(1), m.group(2), val))
                    needs_module = True
                    continue
            elif keyword == "Then":
                m = _THEN_FINDING.fullmatch(body)
                if m:
                    steps.append(("finding", m.group(2), m.group(3)))
                    continue
                m = _THEN_EQUALS.fullmatch(body)
                if m:
                    val = _LiteralParser(m.group(2), bindings).parse()
                    steps.append(("assert", m.group(1), val))
                    continue
        except _LiteralError as exc:
            raise _CompileError(line, exc.detail)
        raise unmatched
    return _Bound(
        criterion_id=criterion.criterion_id,
        covers=criterion.covers,
        module_name=module_name,
        needs_module=needs_module,
        steps=steps,
    )


# ---------------------------------------------------------------------------
# Phase 2: emit (pytest)
# ---------------------------------------------------------------------------


def _py(value) -> str:
    if isinstance(value, _Ref):
        return value.name
    if value is True:
        return "True"
    if value is False:
        return "False"
    if value is None:
        return "None"
    if isinstance(value, dict):
        return "{" + ", ".join(f"{json.dumps(k)}: {_py(v)}" for k, v in value.items()) + "}"
    if isinstance(value, list):
        return "[" + ", ".join(_py(v) for v in value) + "]"
    return json.dumps(value)


def _test_stem(criterion_id: str) -> str:
    return "test_" + criterion_id.lower().replace("-", "_")


def _dual(obj: str, attr: str) -> str:
    return f'({obj}.get("{attr}") if isinstance({obj}, dict) else getattr({obj}, "{attr}", None))'


def _emit_pytest(bound: _Bound) -> str:
    mod = bound.module_name
    lines = [f"# Covers: {bound.covers}"]
    if bound.needs_module:
        lines.append(f"import {mod}")
    lines += ["", "", f"def {_test_stem(bound.criterion_id)}():"]
    body = []
    for step in bound.steps:
        kind = step[0]
        if kind == "bind":
            body.append(f"{step[1]} = {_py(step[2])}")
        elif kind == "construct":
            args = ", ".join(f"{k}={_py(v)}" for k, v in step[3])
            body.append(f"{step[1]} = {mod}.{step[2]}({args})")
        elif kind == "call":
            if step[2] == "kw":
                args = ", ".join(f"{k}={_py(v)}" for k, v in step[3].items())
            else:
                args = ", ".join(_py(v) for v in step[3])
            body.append(f"result = {mod}.{step[1]}({args})")
        elif kind == "http":
            body.append(
                f"result = {mod}.request({json.dumps(step[1])}, {json.dumps(step[2])}, {_py(step[3])})"
            )
        elif kind == "assert":
            body.append(f"assert result.{step[1]} == {_py(step[2])}")
        else:
            body.append(
                f"assert any({_dual('_f', 'severity')} == {json.dumps(step[1])}"
                f" and {_dual('_f', 'rule_id')} == {json.dumps(step[2])}"
                f" for _f in {_dual('result', 'findings')})"
            )
    if not body:
        body = ["pass"]
    lines += ["    " + b for b in body]
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Public primitive
# ---------------------------------------------------------------------------


def compile_criterion(criterion: ParsedCriterion, surface: InterfaceSurface | None = None) -> dict:
    try:
        bound = _bind(criterion, surface)
    except _CompileError as exc:
        return {"status": "error", "message": str(exc)}
    return {"status": "compiled", "source": _emit_pytest(bound)}


# ---------------------------------------------------------------------------
# Corpus reading
# ---------------------------------------------------------------------------


def _fenced(text: str, opener: str):
    """Content of the first fenced block opened by `opener`, and its fence line."""
    lines = text.split("\n")
    for idx, line in enumerate(lines):
        if line.strip() == opener:
            block = []
            for inner in lines[idx + 1:]:
                if inner.strip().startswith("```"):
                    break
                block.append(inner)
            return "\n".join(block), idx + 1
    return None


def _parse_signature(line: str):
    m = _SIGNATURE_RE.match(line)
    if m is None:
        return None
    depth = 0
    parts = []
    current = ""
    for c in line[m.end():]:
        if c in "([{":
            depth += 1
        elif c in ")]}":
            if depth == 0:
                break
            depth -= 1
        if c == "," and depth == 0:
            parts.append(current)
            current = ""
        else:
            current += c
    parts.append(current)
    params = []
    for part in parts:
        name = re.split(r"[:=]", part, maxsplit=1)[0].strip().lstrip("*")
        if _IDENT_RE.fullmatch(name):
            params.append(name)
    return m.group(1), params


def _read_surface(interface_dir: Path, slug: str) -> InterfaceSurface:
    functions = {}
    library = interface_dir / "library.md"
    if library.is_file():
        fence = None
        for line in library.read_text(encoding="utf-8").split("\n"):
            stripped = line.strip()
            if fence is None:
                if stripped.startswith("```"):
                    fence = stripped
            elif stripped.startswith("```"):
                fence = None
            elif fence == "```":
                parsed = _parse_signature(line)
                if parsed is not None:
                    functions[parsed[0]] = parsed[1]
    types = {}
    for path in sorted((interface_dir / "data").glob("*.md")):
        text = path.read_text(encoding="utf-8")
        heading = next((l for l in text.split("\n") if l.startswith("# ")), "")
        m = _TYPE_HEADING_RE.fullmatch(heading)
        if m is None:
            continue
        keys = []
        example = _fenced(text, "```json")
        if example is not None:
            try:
                data = json.loads(example[0])
            except ValueError:
                data = None
            if isinstance(data, dict):
                keys = list(data)
        types[m.group(1)] = keys
    return InterfaceSurface(functions=functions, types=types, module_name=slug.replace("-", "_"))


def _meta(text: str, key: str) -> str:
    m = re.search(rf"(?im)^[^\w\n]*{key}[*_` \t]*:[*_` \t]*(.+?)[*_` \t]*$", text)
    return m.group(1) if m else ""


def _relative(path: Path, repo_root: Path) -> str:
    resolved = path.resolve()
    try:
        return resolved.relative_to(repo_root.resolve()).as_posix()
    except ValueError:
        return str(resolved)


def _write_if_changed(path: Path, source: str) -> None:
    data = source.encode("utf-8")
    if path.is_file() and path.read_bytes() == data:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def _slug(component_id: str) -> str:
    return component_id[len("comp-"):] if component_id.startswith("comp-") else component_id


def compile(component_id: str, repo_root: Path, target: str = "pytest", out_dir: Path | None = None) -> CompileReport:
    if target != "pytest":
        raise ValueError(f"unsupported --target value '{target}'")
    repo_root = Path(repo_root)
    slug = _slug(component_id)
    component_dir = repo_root / "specs" / "components" / slug
    surface = _read_surface(component_dir / "interface", slug)
    out = Path(out_dir) if out_dir is not None else repo_root / "verification" / slug / "compiled"
    outputs = []
    compiled = 0
    errors = 0
    skipped = 0
    for path in sorted((component_dir / "acceptance").glob("*.md")):
        text = path.read_text(encoding="utf-8")
        kind = _meta(text, "kind")
        if kind != "compiled":
            skipped += 1
            continue
        fenced = _fenced(text, "```gherkin")
        gherkin, offset = fenced if fenced is not None else ("", 0)
        criterion = ParsedCriterion(
            criterion_id=path.stem,
            covers=_meta(text, "covers"),
            kind=kind,
            gherkin=gherkin,
            file=_relative(path, repo_root),
        )
        result = compile_criterion(criterion, surface)
        if result["status"] == "compiled":
            test_file = out / (_test_stem(criterion.criterion_id) + ".py")
            _write_if_changed(test_file, result["source"])
            compiled += 1
            outputs.append({
                "criterion_id": criterion.criterion_id,
                "covers": criterion.covers,
                "status": "compiled",
                "file": _relative(test_file, repo_root),
            })
        else:
            errors += 1
            message = _LINE_PREFIX_RE.sub(
                lambda m: f"line {int(m.group(1)) + offset}: ", result["message"], count=1
            )
            outputs.append({
                "criterion_id": criterion.criterion_id,
                "covers": criterion.covers,
                "status": "error",
                "file": criterion.file,
                "message": message,
            })
    return CompileReport(
        outputs=outputs,
        gate_version=GATE_VERSION,
        summary={"compiled": compiled, "errors": errors, "skipped_non_compiled_kind": skipped},
    )


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

_USAGE = "usage: hotdocs compile-criteria <component-id> [--target=pytest] [--out=<dir>] [--repo-root=<dir>]"


def _usage_error(message: str) -> int:
    print(f"error: {message}", file=sys.stderr)
    print(_USAGE, file=sys.stderr)
    return 2


def _git_root() -> Path:
    proc = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    if proc.returncode != 0:
        return Path.cwd()
    return Path(proc.stdout.strip())


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    options = {}
    positional = []
    i = 0
    while i < len(args):
        token = args[i]
        name, eq, value = token.partition("=")
        if name in ("--target", "--out", "--repo-root"):
            if not eq:
                i += 1
                if i >= len(args):
                    return _usage_error(f"missing value for {name}")
                value = args[i]
            options[name] = value
        elif token.startswith("--"):
            return _usage_error(f"unknown option '{token}'")
        else:
            positional.append(token)
        i += 1
    if len(positional) != 1:
        return _usage_error("expected exactly one <component-id>")
    target = options.get("--target", "pytest")
    if target != "pytest":
        return _usage_error(f"unsupported --target value '{target}'")
    repo_root = Path(options["--repo-root"]) if "--repo-root" in options else _git_root()
    slug = _slug(positional[0])
    if not (repo_root / "specs" / "components" / slug).is_dir():
        return _usage_error(f"unknown component id '{positional[0]}'")
    out_dir = Path(options["--out"]) if "--out" in options else None
    report = compile(positional[0], repo_root, target=target, out_dir=out_dir)
    print(json.dumps(asdict(report), indent=2))
    return 1 if report.summary["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
