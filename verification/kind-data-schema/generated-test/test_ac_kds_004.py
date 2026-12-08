# hotdocs-criterion: sha256:2ab5be3386db560264b4b2287dc19fb650204d26bbc766a99b28e0c3258a05e5
import kind_data_schema


BAD_JSON = (
    "{\n"
    "  \"type\": [\"string\", \"string\"],\n"
    "  \"minLength\": -1,\n"
    "  \"minItems\": true,\n"
    "  \"minimum\": \"0\",\n"
    "  \"pattern\": \"(\",\n"
    "  \"enum\": [1, 1.0],\n"
    "  \"anyOf\": [{}],\n"
    "  \"additionalProperties\": 0,\n"
    "  \"items\": [],\n"
    "  \"properties\": {\"a\": 1}\n"
    "}\n"
)


def test_ac_kds_004_each_bad_key_reported_once_in_file_order(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text(BAD_JSON, encoding="utf-8")

    result = kind_data_schema.layout_errors(path)

    assert result == [
        "bad type at /",
        "bad minLength at /",
        "bad minItems at /",
        "bad minimum at /",
        "bad pattern at /",
        "bad enum at /",
        "bad anyOf at /",
        "bad additionalProperties at /",
        "bad items at /",
        "bad properties at /",
    ]