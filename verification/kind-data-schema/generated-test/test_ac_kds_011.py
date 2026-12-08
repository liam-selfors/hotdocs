# hotdocs-criterion: sha256:588ebe552296f67cd4c8818cb17a9a27b7265ca4386aec56613013aa69a3b323
import kind_data_schema


K_SCHEMA = (
    "{\n"
    "  \"type\": \"array\",\n"
    "  \"minItems\": 1,\n"
    "  \"items\": {\n"
    "    \"anyOf\": [\n"
    "      {\"type\": [\"string\", \"integer\"], \"maximum\": 9, \"pattern\": \"^a\"},\n"
    "      {\"const\": null},\n"
    "      {\"enum\": [true]}\n"
    "    ]\n"
    "  }\n"
    "}\n"
)

TWO_SCHEMA = (
    "{\"description\": \"x\", \"anyOf\": [{\"type\": \"string\"}, "
    "{\"type\": \"null\", \"description\": \"none\"}]}\n"
)

LIST_JSON = "[1]\n"


def _check_shape(sites):
    assert isinstance(sites, list)
    for site in sites:
        assert isinstance(site, dict)
        assert list(site.keys()) == ["description"]


def test_k_schema_strength_sites(tmp_path):
    path = tmp_path / "k.schema.json"
    path.write_text(K_SCHEMA, encoding="utf-8")

    sites = kind_data_schema.strength_sites(path)

    _check_shape(sites)
    expected = [
        "/: type widened to null",
        "/: minItems removed",
        "/: items removed",
        "/items: anyOf option 0 removed",
        "/items: anyOf option 1 removed",
        "/items: anyOf option 2 removed",
        "/items/anyOf/0: type loses integer",
        "/items/anyOf/0: maximum removed",
        "/items/anyOf/0: pattern removed",
        "/items/anyOf/1: const removed",
        "/items/anyOf/2: enum removed",
    ]
    assert sites == [{"description": d} for d in expected]


def test_two_schema_strength_sites(tmp_path):
    path = tmp_path / "two.schema.json"
    path.write_text(TWO_SCHEMA, encoding="utf-8")

    sites = kind_data_schema.strength_sites(path)

    _check_shape(sites)
    assert sites == [
        {"description": "/: anyOf option 0 removed"},
        {"description": "/: anyOf option 1 removed"},
        {"description": "/anyOf/0: type widened to null"},
    ]


def test_invalid_layout_list_gives_no_sites(tmp_path):
    path = tmp_path / "list.json"
    path.write_text(LIST_JSON, encoding="utf-8")

    sites = kind_data_schema.strength_sites(path)

    assert sites == []