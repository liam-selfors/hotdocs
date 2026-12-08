Tests import the module as `import kind_data_schema` and call its
functions directly; this component's own tests never use an
`asset_runner` fixture.

Fixtures: write each schema with `path.write_text(text,
encoding="utf-8")` (or `write_bytes` where a criterion gives bytes)
under pytest's `tmp_path`, exactly as the criterion shows it, every
line ending in `\n`, and pass the `Path`. Instances are Python literals
in the test (`True`, `None`), passed as `run("validate", [instance])`.

Named fixtures, each written exactly as shown, every line ending in
`\n`:

- `m.schema.json`:

  ```
  {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "type": "object",
    "properties": {
      "version": {"type": "integer", "minimum": 1},
      "kind": {"enum": ["app", "lib"]},
      "assets": {"type": "array", "items": {"$ref": "#/$defs/asset"}}
    },
    "required": ["version", "kind"],
    "additionalProperties": false,
    "$defs": {
      "asset": {
        "type": "object",
        "properties": {
          "path": {"type": "string", "minLength": 1},
          "size": {"type": ["integer", "null"]}
        },
        "required": ["path"],
        "additionalProperties": false
      }
    }
  }
  ```

- `t.schema.json`:

  ```
  {
    "type": "object",
    "properties": {
      "n": {"type": "number", "minimum": 0, "maximum": 1},
      "i": {"type": "integer"},
      "b": {"type": "boolean"},
      "s": {"type": "string", "minLength": 2, "pattern": "^[a-z]+$"},
      "e": {"enum": [1, "x", null]},
      "c": {"const": {"k": [1, 2]}},
      "u": {"anyOf": [{"type": "string"}, {"type": "integer", "minimum": 5}]},
      "l": {"type": "array", "minItems": 2, "items": {"type": ["string", "null"]}},
      "o": {"$ref": "#/$defs/o"}
    },
    "additionalProperties": {"type": "boolean"},
    "$defs": {
      "o": {
        "type": "object",
        "properties": {"z": {}, "y": {}},
        "required": ["z", "y"],
        "additionalProperties": false
      }
    }
  }
  ```

- `k.schema.json`:

  ```
  {
    "type": "array",
    "minItems": 1,
    "items": {
      "anyOf": [
        {"type": ["string", "integer"], "maximum": 9, "pattern": "^a"},
        {"const": null},
        {"enum": [true]}
      ]
    }
  }
  ```

- `two.schema.json`: the one line
  `{"description": "x", "anyOf": [{"type": "string"}, {"type": "null", "description": "none"}]}`.

Catch failures with `pytest.raises(kind_data_schema.AssetError)` (or
`ValueError` where a criterion says so) and compare `str(excinfo.value)`
exactly where a criterion gives the message. Compare results with `==`
against the exact values given; an expected file text given as a
Python value `v` is `json.dumps(v, indent=2) + "\n"`.

All are `kind: generated-test`, calling the module's functions on
schemas a test writes under `tmp_path`.
