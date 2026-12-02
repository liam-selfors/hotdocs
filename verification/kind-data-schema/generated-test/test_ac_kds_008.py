# hotdocs-criterion: sha256:482f137d79a19eaeb29255b957fa6b771671cd785c42404d6a92513e7052f856
import pytest

import kind_data_schema


T_SCHEMA = (
    "{\n"
    "  \"type\": \"object\",\n"
    "  \"properties\": {\n"
    "    \"n\": {\"type\": \"number\", \"minimum\": 0, \"maximum\": 1},\n"
    "    \"i\": {\"type\": \"integer\"},\n"
    "    \"b\": {\"type\": \"boolean\"},\n"
    "    \"s\": {\"type\": \"string\", \"minLength\": 2, \"pattern\": \"^[a-z]+$\"},\n"
    "    \"e\": {\"enum\": [1, \"x\", null]},\n"
    "    \"c\": {\"const\": {\"k\": [1, 2]}},\n"
    "    \"u\": {\"anyOf\": [{\"type\": \"string\"}, {\"type\": \"integer\", \"minimum\": 5}]},\n"
    "    \"l\": {\"type\": \"array\", \"minItems\": 2, \"items\": {\"type\": [\"string\", \"null\"]}},\n"
    "    \"o\": {\"$ref\": \"#/$defs/o\"}\n"
    "  },\n"
    "  \"additionalProperties\": {\"type\": \"boolean\"},\n"
    "  \"$defs\": {\n"
    "    \"o\": {\n"
    "      \"type\": \"object\",\n"
    "      \"properties\": {\"z\": {}, \"y\": {}},\n"
    "      \"required\": [\"z\", \"y\"],\n"
    "      \"additionalProperties\": false\n"
    "    }\n"
    "  }\n"
    "}\n"
)


@pytest.fixture
def run(tmp_path):
    path = tmp_path / "t.schema.json"
    path.write_text(T_SCHEMA, encoding="utf-8")
    return kind_data_schema.asset_runner(path)


CASES = [
    ({"n": 1, "i": 1, "b": True}, []),
    ({"n": 0.5, "i": -3, "b": False, "zz": True}, []),
    ({"n": True}, ["/n: expected number"]),
    ({"i": 1.0}, ["/i: expected integer"]),
    ({"i": True}, ["/i: expected integer"]),
    ({"b": 1}, ["/b: expected boolean"]),
    ({"s": 5}, ["/s: expected string"]),
    ([], ["/: expected object"]),
    ({"l": ["a", 3, None]}, ["/l/1: expected string or null"]),
    ({"zz": 1}, ["/zz: expected boolean"]),
    ({"a/b": 1}, ["/a~1b: expected boolean"]),
    ({"a~b": 1}, ["/a~0b: expected boolean"]),
]


@pytest.mark.parametrize("instance,expected", CASES, ids=[repr(c[0]) for c in CASES])
def test_ac_kds_008_validate_types_and_pointers(run, instance, expected):
    assert run("validate", [instance]) == expected