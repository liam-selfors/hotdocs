---
id: arch-asset-kind-data-schema
title: Asset kind data-schema
status: draft
owners: [pipeline-team]
depends_on: []
---

# Asset kind `data-schema`

A JSON Schema, in a fixed subset, for data a component writes or reads:
a committed JSON file, a manifest, a configuration file once parsed
(`D406`). It makes a shape stated in prose checkable, and its strength
check makes a suite prove it rejects each wrong shape. `comp-kind-data-schema`
is its adapter.

## Layout

The asset is one UTF-8 file, usually `schemas/<name>.schema.json`,
holding one JSON object: the schema. A **schema** is an object whose
keys are only these:

- `type`: one of `object`, `array`, `string`, `integer`, `number`,
  `boolean`, `null`, or a list of two or more of them, no repeats;
- `properties`: an object of schemas; `required`: a list of distinct
  strings, each a key of `properties`; `additionalProperties`: `false`,
  `true` or a schema;
- `items`: a schema; `minItems`: an integer >= 0;
- `enum`: a non-empty list of distinct values; `const`: any value;
- `minimum`, `maximum`: numbers; `minLength`: an integer >= 0;
  `pattern`: a string Python's `re` compiles;
- `anyOf`: a list of two or more schemas;
- `$ref`: `#/$defs/<name>`, naming a key of the root's `$defs`, and no
  other key beside it but `description`;
- `$defs`, at the root only: an object of schemas;
- `title`, `description`, `$comment`, and at the root `$schema` and
  `$id`: annotations, never checked against data.

A **pointer** names a place as JSON Pointer does, the root written `/`
(`/properties/assets/items`).

`layout_errors` returns `["parse error: not UTF-8"]` alone for a file
that is not UTF-8, `["parse error: line <n>: <message>"]` alone for text
that is not JSON (`<message>` the `json` module's `msg`), and
`["schema must be an object"]` alone for other JSON. Otherwise, walking
the schema with object keys in file order, one error per problem:
`unsupported keyword <key> at <pointer>`, `bad <key> at <pointer>` (a
value not of the form above, `required` naming a key not in
`properties` included) and `unresolved <ref> at <pointer>`. An empty
list means the layout is valid.

## Environment

None: the adapter validates in Python with the standard library.
`provision` always reports exactly `ok` true, `reason` `""`, `versions`
`{}` and `lockfile_sha256` null.

## Surface

The root's property names and its definitions, each definition written
`$defs/<name>`. The interface file lists one per line in a fenced
block:

    schema_version
    assets
    $defs/asset

`surface(asset_file)["names"]` is the sorted list of those names.

## Running criteria

`asset_runner(path)` returns `run(entry, args)`. The one entry is
`validate`: `run("validate", [instance])` checks `instance` against the
root and `run("validate", [instance, "<name>"])` against `$defs/<name>`
(`AssetError("no definition <name>")` when absent). It returns the list
of errors, `[]` when valid, each `<instance pointer>: <message>`:

| Rule failing | Message |
| --- | --- |
| `type` | `expected <type>`, a list as `<a> or <b>` in its order |
| `required` | `missing <name>` |
| `additionalProperties: false` | `unexpected <name>` |
| `enum`, `const` | `not allowed: <value as JSON>` |
| `minimum`, `maximum` | `below <minimum>`, `above <maximum>` |
| `minLength`, `minItems` | `shorter than <n>`, `fewer than <n> items` |
| `pattern` | `does not match <pattern>` |
| `anyOf` | `matches no option` |

A value's type is exact: a `bool` is only `boolean`, an `int` is
`integer` and `number`, a `float` only `number`. At each place the type
is checked first, and a wrong type ends the checks there. Then `enum`,
`const`, `minimum`, `maximum`, `minLength`, `pattern`; for an object
`required` in its listed order, then each of the instance's keys in its
order, checked against its property schema or `additionalProperties`;
for an array `minItems`, then each item. `pattern` matches with
`re.search`. `$ref` checks against the definition it names. Any other
entry raises `AssetError("no entry <entry>")`.

    run = asset_runner("schemas/manifest.schema.json")
    run("validate", [{"schema_version": "x"}])  # -> ["/: missing assets", "/schema_version: expected integer"]

## Strength check

Perturbation. The schema is walked with keys in file order, each place
giving these sites in this order: `type` (one type `t` other than
`null` becomes `[t, "null"]`; a list loses `"null"`, else its last
member), `const` removed, `enum` loses its last value (removed when it
has only one), `minimum`, `maximum`, `minLength`, `pattern` and `minItems`
each removed, `additionalProperties: false` becomes `true`, each
`required` name removed, each `properties` entry removed, `items`
removed, each `anyOf` option removed (`anyOf` replaced by the other
when two remain); then its subschemas, `$defs` last. Each site's
`description` is `<pointer>: <edit>`, as `/properties/kind: type widened
to null` or `/: required assets removed`. `apply_site` writes the edited
schema as `json.dumps(schema, indent=2)` and a newline.

## Test author guidance

Call the schema only through the `asset_runner` fixture:
`run = asset_runner("<declared path>")`, then
`run("validate", [instance])` or `run("validate", [instance, "<definition>"])`,
and compare the returned list with the exact expected errors. Build
each instance in the test as a Python literal, one valid instance that
returns `[]` and, for each rule a criterion names, one instance that
breaks only that rule. A component's real output (a manifest it wrote,
a file it saved, parsed with `json` or `tomllib`) is checked the same
way. Never read the schema file and inspect its keys: a test that
passes because a key is present checks nothing.

## Generator guidance

Write the schema as JSON indented by two spaces, using only the
keywords Layout lists. Every object schema states `additionalProperties`
and lists every property it allows; every property has a
`description`. Use `["<type>", "null"]` only where the interface says a
value may be null, `$defs` for a shape used more than once, and `enum`
for every closed set of strings the interface lists.
