# hotdocs-criterion: sha256:27ada424f2e6504090101545b81d5b623b94ec0d742f6cf0d86710ff0ae880d5
import kind_data_schema


GENERATOR_LINES = [
    'Write the schema as JSON indented by two spaces, using only these',
    'keywords: `type`, `properties`, `required`, `additionalProperties`,',
    '`items`, `minItems`, `enum`, `const`, `minimum`, `maximum`,',
    '`minLength`, `pattern` (Python `re`, matched with `re.search`, written',
    'exactly as the interface gives it), `anyOf`, `$ref` (only `#/$defs/<name>`), `$defs`',
    '(at the root only), and the annotations `title`, `description`,',
    '`$comment`, `$schema` and `$id`. Every object schema states',
    '`additionalProperties` and lists every property it allows; every',
    'property has a `description`. Use `["<type>", "null"]` only where the',
    'interface says a value may be null, `$defs` exactly for the definitions the',
    'interface names, and `enum` for',
    'every closed set of strings the interface lists.',
]

TEST_AUTHOR_LINES = [
    'Call the schema only through the `asset_runner` fixture:',
    '`run = asset_runner("<declared path>")`, then',
    '`run("validate", [instance])` or `run("validate", [instance, "<definition>"])`,',
    'and compare the returned list with the exact expected errors. Build',
    'each instance in the test as a Python literal, one valid instance that',
    'returns `[]` and, for each rule a criterion names, one instance that',
    "breaks only that rule. A component's real output (a manifest it wrote,",
    'a file it saved, parsed with `json` or `tomllib`) is checked the same',
    'way. Each error is `<pointer>: <message>`, the pointer of the failing',
    'value (`/` the root, `/entries/0/file` deeper, `~` and `/` in a key',
    'written `~0` and `~1`); `missing <name>` and `unexpected <name>` are at',
    "the object's pointer. Messages: `expected <type>` (a list as `<a> or",
    '<b>`), `missing <name>`, `unexpected <name>`, `not allowed: <value>`,',
    '`below <n>`, `above <n>`, `shorter than <n>`, `fewer than <n> items`,',
    '`does not match <pattern>`, `matches no option`, each value written',
    'with `json.dumps`. A wrong type ends the checks at that place; an',
    "object reports `missing` names in the schema's `required` order, then",
    'its own keys in their order. Never read the schema file and inspect its',
    'keys: a test that passes because a key is present checks nothing.',
]

GENERATOR_TEXT = "\n".join(GENERATOR_LINES).strip()
TEST_AUTHOR_TEXT = "\n".join(TEST_AUTHOR_LINES).strip()


def test_ac_kds_014_guidance_returns_exact_texts_in_new_dicts():
    expected = {"generator": GENERATOR_TEXT, "test_author": TEST_AUTHOR_TEXT}

    first = kind_data_schema.guidance()
    second = kind_data_schema.guidance()

    assert isinstance(first, dict)
    assert isinstance(second, dict)
    assert first == expected
    assert second == expected

    first["generator"] = "changed"

    assert second["generator"] == GENERATOR_TEXT
    assert second == expected
    assert kind_data_schema.guidance() == expected