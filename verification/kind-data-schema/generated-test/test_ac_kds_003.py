# hotdocs-criterion: sha256:7585167c8b6cf6edb2a189c06c0a627692b2223c490088424d864cd62e381e28
import kind_data_schema


UNSUP = (
    "{\n"
    "  \"type\": \"object\",\n"
    "  \"format\": \"date\",\n"
    "  \"properties\": {\"a\": {\"oneOf\": [], \"type\": \"text\"}},\n"
    "  \"required\": [\"a\", \"b\"],\n"
    "  \"items\": {\"$defs\": {}}\n"
    "}\n"
)

REFS = (
    "{\n"
    "  \"$id\": \"x\",\n"
    "  \"properties\": {\n"
    "    \"a\": {\"$ref\": \"#/$defs/x\"},\n"
    "    \"b\": {\"$ref\": \"#/$defs/d\", \"type\": \"string\"},\n"
    "    \"c\": {\"$ref\": \"defs/d\"},\n"
    "    \"d\": {\"$ref\": \"#/$defs/d\", \"description\": \"ok\"}\n"
    "  },\n"
    "  \"$defs\": {\"d\": {\"title\": 5, \"$comment\": \"c\", \"type\": \"nul\"}}\n"
    "}\n"
)

CYC = (
    "{\n"
    "  \"$defs\": {\n"
    "    \"a\": {\"$ref\": \"#/$defs/b\"},\n"
    "    \"b\": {\"anyOf\": [{\"$ref\": \"#/$defs/a\"}, {\"type\": \"null\"}]},\n"
    "    \"c\": {\"items\": {\"$ref\": \"#/$defs/c\"}}\n"
    "  }\n"
    "}\n"
)


def _write(tmp_path, name, text):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def test_unsupported_keywords_and_bad_values(tmp_path):
    path = _write(tmp_path, "unsup.json", UNSUP)
    assert kind_data_schema.layout_errors(path) == [
        "unsupported keyword format at /",
        "unsupported keyword oneOf at /properties/a",
        "bad type at /properties/a",
        "bad required at /",
        "unsupported keyword $defs at /items",
    ]


def test_refs_unresolved_and_bad(tmp_path):
    path = _write(tmp_path, "refs.json", REFS)
    assert kind_data_schema.layout_errors(path) == [
        "unresolved #/$defs/x at /properties/a",
        "bad $ref at /properties/b",
        "bad $ref at /properties/c",
        "bad type at /$defs/d",
    ]


def test_ref_cycles(tmp_path):
    path = _write(tmp_path, "cyc.json", CYC)
    assert kind_data_schema.layout_errors(path) == [
        "ref cycle at /$defs/a",
        "ref cycle at /$defs/b",
    ]