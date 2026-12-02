# hotdocs-criterion: sha256:4fa52f4e98843b3c7f5849fb89f2b816d8aee8759cd8d83e7bb322f9823d4729
import kind_data_schema


M_SCHEMA = (
    "{\n"
    "  \"$schema\": \"https://json-schema.org/draft/2020-12/schema\",\n"
    "  \"type\": \"object\",\n"
    "  \"properties\": {\n"
    "    \"version\": {\"type\": \"integer\", \"minimum\": 1},\n"
    "    \"kind\": {\"enum\": [\"app\", \"lib\"]},\n"
    "    \"assets\": {\"type\": \"array\", \"items\": {\"$ref\": \"#/$defs/asset\"}}\n"
    "  },\n"
    "  \"required\": [\"version\", \"kind\"],\n"
    "  \"additionalProperties\": false,\n"
    "  \"$defs\": {\n"
    "    \"asset\": {\n"
    "      \"type\": \"object\",\n"
    "      \"properties\": {\n"
    "        \"path\": {\"type\": \"string\", \"minLength\": 1},\n"
    "        \"size\": {\"type\": [\"integer\", \"null\"]}\n"
    "      },\n"
    "      \"required\": [\"path\"],\n"
    "      \"additionalProperties\": false\n"
    "    }\n"
    "  }\n"
    "}\n"
)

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

LIST_JSON = "[1]\n"


def test_ac_kds_005_m_schema_surface(tmp_path):
    path = tmp_path / "m.schema.json"
    path.write_text(M_SCHEMA, encoding="utf-8")
    assert kind_data_schema.surface(path) == {
        "names": ["$defs/asset", "assets", "kind", "version"]
    }


def test_ac_kds_005_t_schema_surface(tmp_path):
    path = tmp_path / "t.schema.json"
    path.write_text(T_SCHEMA, encoding="utf-8")
    assert kind_data_schema.surface(path) == {
        "names": ["$defs/o", "b", "c", "e", "i", "l", "n", "o", "s", "u"]
    }


def test_ac_kds_005_list_json_surface(tmp_path):
    path = tmp_path / "list.json"
    path.write_text(LIST_JSON, encoding="utf-8")
    assert kind_data_schema.surface(path) == {"names": []}