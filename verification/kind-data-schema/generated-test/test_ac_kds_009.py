# hotdocs-criterion: sha256:a20a5d694248637f41d67bb4077bab69e0b004055c5490a3df6702b30460aa2e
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


CASES = [
    # number bounds
    ({"n": 2}, ["/n: above 1"]),
    ({"n": -0.5}, ["/n: below 0"]),
    # string minLength and pattern, in that order
    ({"s": "A"}, ["/s: shorter than 2", "/s: does not match ^[a-z]+$"]),
    ({"s": "xA"}, ["/s: does not match ^[a-z]+$"]),
    ({"s": "ok"}, []),
    # enum with JSON-equality and exact bool handling
    ({"e": 1.0}, []),
    ({"e": None}, []),
    ({"e": True}, ["/e: not allowed: true"]),
    ({"e": "y"}, ["/e: not allowed: \"y\""]),
    # const with JSON-equality over nested values
    ({"c": {"k": [1, 2]}}, []),
    ({"c": {"k": [1.0, 2]}}, []),
    ({"c": {"k": [2, 1]}}, ["/c: not allowed: {\"k\": [2, 1]}"]),
    # anyOf
    ({"u": "a"}, []),
    ({"u": 7}, []),
    ({"u": 3}, ["/u: matches no option"]),
    ({"u": None}, ["/u: matches no option"]),
]


@pytest.fixture
def run(tmp_path):
    path = tmp_path / "t.schema.json"
    path.write_text(T_SCHEMA, encoding="utf-8")
    return kind_data_schema.asset_runner(path)


@pytest.mark.parametrize(
    "instance,expected",
    CASES,
    ids=[repr(c[0]) for c in CASES],
)
def test_ac_kds_009_validate_messages(run, instance, expected):
    assert run("validate", [instance]) == expected