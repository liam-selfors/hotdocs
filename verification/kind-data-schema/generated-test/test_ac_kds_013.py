# hotdocs-criterion: sha256:0795f4c3c1bbaace2bef34f3048581457fd7873c921bfa2bf936f65f544c3354
import json

import pytest

import kind_data_schema


M_TEXT = (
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

K_TEXT = (
    '{\n'
    '  "type": "array",\n'
    '  "minItems": 1,\n'
    '  "items": {\n'
    '    "anyOf": [\n'
    '      {"type": ["string", "integer"], "maximum": 9, "pattern": "^a"},\n'
    '      {"const": null},\n'
    '      {"enum": [true]}\n'
    '    ]\n'
    '  }\n'
    '}\n'
)

TWO_TEXT = (
    '{"description": "x", "anyOf": [{"type": "string"}, '
    '{"type": "null", "description": "none"}]}\n'
)


def _write(directory, name, text):
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / name
    path.write_text(text, encoding="utf-8")
    return path


def _expected_text(value):
    return json.dumps(value, indent=2) + "\n"


def test_two_anyof_option_0_removed(tmp_path):
    path = _write(tmp_path / "two", "two.schema.json", TWO_TEXT)
    kind_data_schema.apply_site(path, {"description": "/: anyOf option 0 removed"})
    expected = {"description": "none", "type": "null"}
    text = path.read_bytes().decode("utf-8")
    assert json.loads(text) == expected
    assert list(json.loads(text).keys()) == ["description", "type"]
    assert text == _expected_text(expected)


def test_k_items_anyof_0_type_loses_integer(tmp_path):
    path = _write(tmp_path / "k1", "k.schema.json", K_TEXT)
    kind_data_schema.apply_site(
        path, {"description": "/items/anyOf/0: type loses integer"}
    )
    expected = {
        "type": "array",
        "minItems": 1,
        "items": {
            "anyOf": [
                {"type": "string", "maximum": 9, "pattern": "^a"},
                {"const": None},
                {"enum": [True]},
            ]
        },
    }
    text = path.read_bytes().decode("utf-8")
    assert json.loads(text) == expected
    assert text == _expected_text(expected)


def test_k_items_anyof_option_1_removed(tmp_path):
    path = _write(tmp_path / "k2", "k.schema.json", K_TEXT)
    kind_data_schema.apply_site(
        path, {"description": "/items: anyOf option 1 removed"}
    )
    expected = {
        "type": "array",
        "minItems": 1,
        "items": {
            "anyOf": [
                {"type": ["string", "integer"], "maximum": 9, "pattern": "^a"},
                {"enum": [True]},
            ]
        },
    }
    text = path.read_bytes().decode("utf-8")
    assert json.loads(text) == expected
    assert text == _expected_text(expected)


def test_m_property_version_removed(tmp_path):
    path = _write(tmp_path / "m", "m.schema.json", M_TEXT)
    kind_data_schema.apply_site(
        path, {"description": "/: property version removed"}
    )
    expected = json.loads(M_TEXT)
    del expected["properties"]["version"]
    expected["required"] = ["kind"]
    text = path.read_bytes().decode("utf-8")
    result = json.loads(text)
    assert result == expected
    assert "version" not in result["properties"]
    assert result["required"] == ["kind"]
    assert list(result.keys()) == list(expected.keys())
    assert list(result["properties"].keys()) == ["kind", "assets"]
    assert text == _expected_text(expected)


def test_k_unknown_site_raises_value_error_and_leaves_file(tmp_path):
    path = _write(tmp_path / "k3", "k.schema.json", K_TEXT)
    before = path.read_bytes()
    with pytest.raises(ValueError):
        kind_data_schema.apply_site(path, {"description": "/: maximum removed"})
    assert path.read_bytes() == before