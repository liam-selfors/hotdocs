# hotdocs-criterion: sha256:f6a9ba39f660db679ccdd04df768d2ee1a573db5f40574c0a722fe66bb178ace
import pytest

import kind_data_schema


M_SCHEMA = (
    '{\n'
    '  "$schema": "https://json-schema.org/draft/2020-12/schema",\n'
    '  "type": "object",\n'
    '  "properties": {\n'
    '    "version": {"type": "integer", "minimum": 1},\n'
    '    "kind": {"enum": ["app", "lib"]},\n'
    '    "assets": {"type": "array", "items": {"$ref": "#/$defs/asset"}}\n'
    '  },\n'
    '  "required": ["version", "kind"],\n'
    '  "additionalProperties": false,\n'
    '  "$defs": {\n'
    '    "asset": {\n'
    '      "type": "object",\n'
    '      "properties": {\n'
    '        "path": {"type": "string", "minLength": 1},\n'
    '        "size": {"type": ["integer", "null"]}\n'
    '      },\n'
    '      "required": ["path"],\n'
    '      "additionalProperties": false\n'
    '    }\n'
    '  }\n'
    '}\n'
)


STRONG = [
    ({"version": 2, "kind": "lib", "assets": [{"path": "a.js", "size": None}]}, []),
    (None, ["/: expected object"]),
    ({}, ["/: missing version", "/: missing kind"]),
    ({"version": 0, "kind": "app", "x": 1}, ["/version: below 1", "/: unexpected x"]),
    ({"version": None, "kind": "app"}, ["/version: expected integer"]),
    ({"version": 1, "kind": "app", "assets": None}, ["/assets: expected array"]),
    (
        {"version": 1, "kind": "app", "assets": [None, {"path": "", "x": 1}, {}, {"path": None}]},
        [
            "/assets/0: expected object",
            "/assets/1/path: shorter than 1",
            "/assets/1: unexpected x",
            "/assets/2: missing path",
            "/assets/3/path: expected string",
        ],
    ),
]

WEAK = STRONG[:6]

WEAK_SURVIVORS = {
    "/properties/assets: items removed",
    "/$defs/asset: type widened to null",
    "/$defs/asset: additionalProperties set to true",
    "/$defs/asset: required path removed",
    "/$defs/asset/properties/path: type widened to null",
    "/$defs/asset/properties/path: minLength removed",
}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def suite_passes(path, suite):
    run = kind_data_schema.asset_runner(path)
    for instance, expected in suite:
        try:
            result = run("validate", [instance])
        except kind_data_schema.AssetError:
            return False
        if result != expected:
            return False
    return True


def test_ac_kds_012_calibration_pair(tmp_path):
    original = tmp_path / "orig" / "m.schema.json"
    original.parent.mkdir()
    original.write_text(M_SCHEMA, encoding="utf-8")

    # Each suite passes on the unmutated schema.
    assert suite_passes(original, STRONG)
    assert suite_passes(original, WEAK)

    sites = kind_data_schema.strength_sites(original)
    assert len(sites) == 20
    descriptions = [field(s, "description") for s in sites]
    assert len(set(descriptions)) == 20
    assert WEAK_SURVIVORS <= set(descriptions)

    strong_killed = []
    weak_survived = []
    for index, site in enumerate(sites):
        description = field(site, "description")

        strong_dir = tmp_path / ("strong_" + str(index))
        strong_dir.mkdir()
        strong_copy = strong_dir / "m.schema.json"
        strong_copy.write_text(M_SCHEMA, encoding="utf-8")
        kind_data_schema.apply_site(strong_copy, site)
        if not suite_passes(strong_copy, STRONG):
            strong_killed.append(description)

        weak_dir = tmp_path / ("weak_" + str(index))
        weak_dir.mkdir()
        weak_copy = weak_dir / "m.schema.json"
        weak_copy.write_text(M_SCHEMA, encoding="utf-8")
        kind_data_schema.apply_site(weak_copy, site)
        if suite_passes(weak_copy, WEAK):
            weak_survived.append(description)

    # Strong suite kills every site: 20 of 20, at or above the 80% bar.
    assert len(strong_killed) == 20
    assert len(strong_killed) / len(sites) >= 0.8

    # Weak suite kills exactly 14 of 20, below the bar.
    assert len(sites) - len(weak_survived) == 14
    assert (len(sites) - len(weak_survived)) / len(sites) < 0.8
    assert set(weak_survived) == WEAK_SURVIVORS
    assert len(weak_survived) == 6