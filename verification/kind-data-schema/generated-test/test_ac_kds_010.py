# hotdocs-criterion: sha256:3083db1b85c1cb4932ea45baf50e25ef964d951a98f9088494c875351f3ac8ca
import pytest

import kind_data_schema


T_SCHEMA_TEXT = (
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
    path.write_text(T_SCHEMA_TEXT, encoding="utf-8")
    return kind_data_schema.asset_runner(path)


def test_ref_object_missing_and_unexpected_in_order(run):
    assert run("validate", [{"o": {"x": 1}}]) == [
        "/o: missing z",
        "/o: missing y",
        "/o: unexpected x",
    ]


def test_ref_object_valid(run):
    assert run("validate", [{"o": {"y": 1, "z": 2}}]) == []


def test_list_fewer_than_min_items(run):
    assert run("validate", [{"l": ["a"]}]) == ["/l: fewer than 2 items"]


def test_check_order_across_keys_and_places(run):
    assert run("validate", [{"n": "1", "s": "", "l": [1]}]) == [
        "/n: expected number",
        "/s: shorter than 2",
        "/s: does not match ^[a-z]+$",
        "/l: fewer than 2 items",
        "/l/0: expected string or null",
    ]