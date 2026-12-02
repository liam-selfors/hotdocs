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
  `$id`: annotations, never checked against data, any value.

A **number** is an `int` or `float`, never a `bool`; an **integer** an
`int`, never a `bool`. Two values are **JSON-equal** when both are
`bool`s and equal, both numbers and equal (`1` and `1.0`), both strings
or both null and equal, both lists of the same length JSON-equal item
by item, or both objects with the same keys JSON-equal key by key;
`enum`'s values are distinct when no two are JSON-equal.

A **pointer** names a place as JSON Pointer does, the root written `/`
(`/properties/assets/items`), each key with `~` written `~0` and `/`
written `~1`.

`layout_errors` returns `["parse error: not UTF-8"]` alone for a file
that is not UTF-8, `["parse error: line <n>: <message>"]` alone for text
that is not JSON (`<n>` and `<message>` the `json.JSONDecodeError`'s
`lineno` and `msg`), and
`["schema must be an object"]` alone for other JSON. Otherwise, walking
the schema with object keys in file order, one error per problem:
`unsupported keyword <key> at <pointer>` (`$defs`, `$schema` and `$id`
below the root included), `bad <key> at <pointer>` (a
value not of the form above: a subschema that is not an object,
`required` naming a key not in its place's `properties`, and `$ref`
with another key beside it but `description` included) and
`unresolved <ref> at <pointer>` (`<ref>` the `$ref` value, its name not
a key of the root's `$defs` wherever that key stands), and, after the
walk, `ref cycle at /$defs/<name>` for each definition, in `$defs`
order, from which following only `$ref`s and `anyOf` options, the places
checked against the same value, leads back to itself. `<pointer>` is
the place holding the key. A key's subschemas are walked, depth first,
before the place's next key; a bad key's are not. An empty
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
is checked first, and a wrong type ends the checks there. Then `enum`
and `const` (each failing when no value is JSON-equal to the instance),
for a number `minimum` and `maximum`, for a string `minLength` (in
characters) and `pattern`, then `anyOf` (failing when every option
returns errors; theirs are not reported); for an object
`required` in its listed order, then each of the instance's keys in its
order, checked against its property schema or `additionalProperties`;
for an array `minItems`, then each item. `pattern` matches with
`re.search`. `$ref` checks against the definition it names. `missing`
and `unexpected` are reported at the object's pointer, an item's
pointer ends in its index, a definition's errors start at `/`, and every
value in a message (`<value>`, `<minimum>`, `<maximum>`) is written with
`json.dumps`. Any other
entry raises `AssetError("no entry <entry>")`.

    run = asset_runner("schemas/manifest.schema.json")
    run("validate", [{"schema_version": "x"}])  # -> ["/: missing assets", "/schema_version: expected integer"]

## Strength check

Perturbation. The schema is walked with keys in file order, each place
giving these sites in this order, each `description` being
`<pointer>: <edit>` with `<edit>` as given:

| Site | Edit | `<edit>` |
| --- | --- | --- |
| `type` one type `t` other than `null` | becomes `[t, "null"]` | `type widened to null` |
| `type` a list | loses `"null"`, else its last member `m`; one member left is written as a string | `type loses null`, `type loses <m>` |
| `const` | removed | `const removed` |
| `enum` | loses its last value `v` (removed when it has only one) | `enum loses <v as json.dumps>`, `enum removed` |
| `minimum`, `maximum`, `minLength`, `pattern`, `minItems`, in that order | removed | `<key> removed` |
| `additionalProperties: false` | becomes `true` | `additionalProperties set to true` |
| each `required` name `n` | removed | `required <n> removed` |
| each `properties` entry `n` | removed, and `n` from `required` | `property <n> removed` |
| `items` | removed | `items removed` |
| each `anyOf` option, index `i` | removed; when two remain, `anyOf` is deleted and the other option's keys set on the place with `dict.update` | `anyOf option <i> removed` |

Then come its subschemas' sites, each subschema walked the same way in
the place's key order (each `properties` value, an
`additionalProperties` schema, `items`, each `anyOf` option), the
root's `$defs` values last; a place with `$ref` gives no site of its
own. Examples: `/properties/kind: type widened to null`,
`/: required assets removed`. `apply_site` writes the edited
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
way. Each error is `<pointer>: <message>`, the pointer of the failing
value (`/` the root, `/entries/0/file` deeper, `~` and `/` in a key
written `~0` and `~1`); `missing <name>` and `unexpected <name>` are at
the object's pointer. Messages: `expected <type>` (a list as `<a> or
<b>`), `missing <name>`, `unexpected <name>`, `not allowed: <value>`,
`below <n>`, `above <n>`, `shorter than <n>`, `fewer than <n> items`,
`does not match <pattern>`, `matches no option`, each value written
with `json.dumps`. A wrong type ends the checks at that place; an
object reports `missing` names in the schema's `required` order, then
its own keys in their order. Never read the schema file and inspect its
keys: a test that passes because a key is present checks nothing.

## Generator guidance

Write the schema as JSON indented by two spaces, using only these
keywords: `type`, `properties`, `required`, `additionalProperties`,
`items`, `minItems`, `enum`, `const`, `minimum`, `maximum`,
`minLength`, `pattern` (Python `re`, matched with `re.search`, written
exactly as the interface gives it), `anyOf`, `$ref` (only `#/$defs/<name>`), `$defs`
(at the root only), and the annotations `title`, `description`,
`$comment`, `$schema` and `$id`. Every object schema states
`additionalProperties` and lists every property it allows; every
property has a `description`. Use `["<type>", "null"]` only where the
interface says a value may be null, `$defs` for each definition the
interface names and for a shape used more than once, and `enum` for
every closed set of strings the interface lists.
