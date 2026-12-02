# hotdocs-criterion: sha256:493b3447cd8f4cf99fb58761fe1dc36067f528c5953b7662de1f14e2da325d59
import kind_data_schema


M_SCHEMA = (
    "{\n"
    '  "$schema": "https://json-schema.org/draft/2020-12/schema",\n'
    '  "type": "object",\n'
    '  "properties": {\n'
    '    "version": {"type": "integer", "minimum": 1},\n'
    '    "kind": {"enum": ["app", "lib"]},\n'
    '    "assets": {"type": "array", "items": {"$ref": "#/$defs/asset"}}\n'
    "  },\n"
    '  "required": ["version", "kind"],\n'
    '  "additionalProperties": false,\n'
    '  "$defs": {\n'
    '    "asset": {\n'
    '      "type": "object",\n'
    '      "properties": {\n'
    '        "path": {"type": "string", "minLength": 1},\n'
    '        "size": {"type": ["integer", "null"]}\n'
    "      },\n"
    '      "required": ["path"],\n'
    '      "additionalProperties": false\n'
    "    }\n"
    "  }\n"
    "}\n"
)

T_SCHEMA = (
    "{\n"
    '  "type": "object",\n'
    '  "properties": {\n'
    '    "n": {"type": "number", "minimum": 0, "maximum": 1},\n'
    '    "i": {"type": "integer"},\n'
    '    "b": {"type": "boolean"},\n'
    '    "s": {"type": "string", "minLength": 2, "pattern": "^[a-z]+$"},\n'
    '    "e": {"enum": [1, "x", null]},\n'
    '    "c": {"const": {"k": [1, 2]}},\n'
    '    "u": {"anyOf": [{"type": "string"}, {"type": "integer", "minimum": 5}]},\n'
    '    "l": {"type": "array", "minItems": 2, "items": {"type": ["string", "null"]}},\n'
    '    "o": {"$ref": "#/$defs/o"}\n'
    "  },\n"
    '  "additionalProperties": {"type": "boolean"},\n'
    '  "$defs": {\n'
    '    "o": {\n'
    '      "type": "object",\n'
    '      "properties": {"z": {}, "y": {}},\n'
    '      "required": ["z", "y"],\n'
    '      "additionalProperties": false\n'
    "    }\n"
    "  }\n"
    "}\n"
)


def _write(tmp_path, name, text):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def test_utf8_error(tmp_path):
    path = tmp_path / "utf.json"
    path.write_bytes(b'{"title": "\xff"}\n')
    assert kind_data_schema.layout_errors(path) == ["parse error: not UTF-8"]


def test_syntax_error(tmp_path):
    path = _write(tmp_path, "syntax.json", '{\n  "type" "object"\n}\n')
    assert kind_data_schema.layout_errors(path) == [
        "parse error: line 2: Expecting ':' delimiter"
    ]


def test_empty_file(tmp_path):
    path = _write(tmp_path, "empty.json", "")
    assert kind_data_schema.layout_errors(path) == [
        "parse error: line 1: Expecting value"
    ]


def test_list_not_object(tmp_path):
    path = _write(tmp_path, "list.json", "[1]\n")
    assert kind_data_schema.layout_errors(path) == ["schema must be an object"]


def test_string_not_object(tmp_path):
    path = _write(tmp_path, "text.json", '"object"\n')
    assert kind_data_schema.layout_errors(path) == ["schema must be an object"]


def test_m_schema_valid(tmp_path):
    path = _write(tmp_path, "m.schema.json", M_SCHEMA)
    assert kind_data_schema.layout_errors(path) == []


def test_t_schema_valid(tmp_path):
    path = _write(tmp_path, "t.schema.json", T_SCHEMA)
    assert kind_data_schema.layout_errors(path) == []