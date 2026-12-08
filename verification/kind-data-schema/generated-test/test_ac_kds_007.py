# hotdocs-criterion: sha256:bdca1dbc2422617f36762d5a8135cd36c26b32fd637e6de37faf03d108e1b5c7
import pytest

import kind_data_schema


M_SCHEMA = (
    '{\n'
    '  "$schema": "https://json-schema.org/draft/2020-12/schema",\n'
    '  "type": "object",\n'
    '  "properties": {\n'
    '    "version": {"type": "integer", "minimum": 1},\n'
    '    "kind": {"enum": ["app", "lib"]},\n'
    '    "assets": {"type": "array", "items": {"$ref": "#/$defs/asset"}}\n'
    '  },\n'
    '  "required": ["version", "kind"],\n'
    '  "additionalProperties": false,\n'
    '  "$defs": {\n'
    '    "asset": {\n'
    '      "type": "object",\n'
    '      "properties": {\n'
    '        "path": {"type": "string", "minLength": 1},\n'
    '        "size": {"type": ["integer", "null"]}\n'
    '      },\n'
    '      "required": ["path"],\n'
    '      "additionalProperties": false\n'
    '    }\n'
    '  }\n'
    '}\n'
)

T_SCHEMA = (
    '{\n'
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
    '  },\n'
    '  "additionalProperties": {"type": "boolean"},\n'
    '  "$defs": {\n'
    '    "o": {\n'
    '      "type": "object",\n'
    '      "properties": {"z": {}, "y": {}},\n'
    '      "required": ["z", "y"],\n'
    '      "additionalProperties": false\n'
    '    }\n'
    '  }\n'
    '}\n'
)

ARGS_MESSAGE = "validate takes [instance] or [instance, definition]"


@pytest.fixture
def paths(tmp_path):
    m_path = tmp_path / "m.schema.json"
    t_path = tmp_path / "t.schema.json"
    m_path.write_text(M_SCHEMA, encoding="utf-8")
    t_path.write_text(T_SCHEMA, encoding="utf-8")
    return m_path, t_path


def test_validate_results(paths):
    m_path, t_path = paths
    run_m = kind_data_schema.asset_runner(m_path)
    run_t = kind_data_schema.asset_runner(t_path)

    assert run_m("validate", [{"version": "x"}]) == [
        "/: missing kind",
        "/version: expected integer",
    ]
    assert run_t("validate", [{"y": 1}, "o"]) == ["/: missing z"]
    assert run_t("validate", [{"x": 1}, "o"]) == [
        "/: missing z",
        "/: missing y",
        "/: unexpected x",
    ]


def test_errors_raised(paths):
    _, t_path = paths
    run_t = kind_data_schema.asset_runner(t_path)

    with pytest.raises(kind_data_schema.AssetError) as excinfo:
        run_t("validate", [{}, "p"])
    assert str(excinfo.value) == "no definition p"

    with pytest.raises(kind_data_schema.AssetError) as excinfo:
        run_t("check", [{}])
    assert str(excinfo.value) == "no entry check"

    with pytest.raises(kind_data_schema.AssetError) as excinfo:
        run_t("validate", [])
    assert str(excinfo.value) == ARGS_MESSAGE

    with pytest.raises(kind_data_schema.AssetError) as excinfo:
        run_t("validate", [{}, 1])
    assert str(excinfo.value) == ARGS_MESSAGE


def test_file_read_at_each_call(paths):
    m_path, _ = paths
    run_m = kind_data_schema.asset_runner(m_path)

    m_path.write_text("[1]\n", encoding="utf-8")

    with pytest.raises(kind_data_schema.AssetError) as excinfo:
        run_m("validate", [{}])
    assert str(excinfo.value) == "invalid layout: schema must be an object"

    with pytest.raises(kind_data_schema.AssetError) as excinfo:
        run_m("check", [])
    assert str(excinfo.value) == "no entry check"

    m_path.write_text('{"type": "string"}\n', encoding="utf-8")

    assert run_m("validate", [3]) == ["/: expected string"]