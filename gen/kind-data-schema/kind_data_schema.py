"""Adapter for the `data-schema` asset kind.

Checks that a schema file is a JSON Schema in the kind's fixed subset,
lists its surface, validates JSON values against it, and lists and
applies the one-rule perturbations of its strength check.
"""
import functools
import json
import re

KIND = "data-schema"
GATE_VERSION = "kind-data-schema@1.0.0"


class AssetError(Exception):
    """The one exception the callable `asset_runner` returns raises."""


_ANNOTATIONS = ("title", "description", "$comment")
_ROOT_ANNOTATIONS = ("$schema", "$id")
_REF_PREFIX = "#/$defs/"


def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _is_integer(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _is_count(value):
    return _is_integer(value) and value >= 0


_HAS_TYPE = {
    "object": lambda v: isinstance(v, dict),
    "array": lambda v: isinstance(v, list),
    "string": lambda v: isinstance(v, str),
    "integer": _is_integer,
    "number": _is_number,
    "boolean": lambda v: isinstance(v, bool),
    "null": lambda v: v is None,
}


def _json_equal(a, b):
    if isinstance(a, bool) or isinstance(b, bool):
        return isinstance(a, bool) and isinstance(b, bool) and a == b
    if _is_number(a) and _is_number(b):
        return a == b
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_json_equal(x, y) for x, y in zip(a, b))
    if isinstance(a, dict) and isinstance(b, dict):
        return set(a) == set(b) and all(_json_equal(a[k], b[k]) for k in a)
    return type(a) is type(b) and a == b


def _escape(key):
    return key.replace("~", "~0").replace("/", "~1")


def _child(pointer, key):
    return ("" if pointer == "/" else pointer) + "/" + _escape(key)


# ---------------------------------------------------------------- layout


def _type_ok(value, place):
    if isinstance(value, str):
        return value in _HAS_TYPE
    return (
        isinstance(value, list)
        and len(value) >= 2
        and all(isinstance(t, str) and t in _HAS_TYPE for t in value)
        and len(set(value)) == len(value)
    )


def _schemas_ok(value, place):
    return isinstance(value, dict) and all(isinstance(s, dict) for s in value.values())


def _required_ok(value, place):
    props = place.get("properties")
    if not isinstance(props, dict):
        props = {}
    return (
        isinstance(value, list)
        and all(isinstance(n, str) for n in value)
        and len(set(value)) == len(value)
        and all(n in props for n in value)
    )


def _enum_ok(value, place):
    if not isinstance(value, list) or not value:
        return False
    for i, a in enumerate(value):
        for b in value[i + 1:]:
            if _json_equal(a, b):
                return False
    return True


def _pattern_ok(value, place):
    if not isinstance(value, str):
        return False
    try:
        re.compile(value)
    except re.error:
        return False
    return True


def _any_of_ok(value, place):
    return (
        isinstance(value, list)
        and len(value) >= 2
        and all(isinstance(s, dict) for s in value)
    )


def _ref_ok(value, place):
    return (
        isinstance(value, str)
        and value.startswith(_REF_PREFIX)
        and all(k in ("$ref", "description") for k in place)
    )


_CHECKS = {
    "type": _type_ok,
    "properties": _schemas_ok,
    "required": _required_ok,
    "additionalProperties": lambda v, p: isinstance(v, (bool, dict)),
    "items": lambda v, p: isinstance(v, dict),
    "minItems": lambda v, p: _is_count(v),
    "enum": _enum_ok,
    "const": lambda v, p: True,
    "minimum": lambda v, p: _is_number(v),
    "maximum": lambda v, p: _is_number(v),
    "minLength": lambda v, p: _is_count(v),
    "pattern": _pattern_ok,
    "anyOf": _any_of_ok,
    "$ref": _ref_ok,
    "$defs": _schemas_ok,
}


def _subschemas(pointer, key, value):
    here = _child(pointer, key)
    if key in ("properties", "$defs"):
        return [(sub, _child(here, name)) for name, sub in value.items()]
    if key == "anyOf":
        return [(sub, _child(here, str(i))) for i, sub in enumerate(value)]
    if key == "items" or (key == "additionalProperties" and isinstance(value, dict)):
        return [(value, here)]
    return []


def _walk(place, pointer, is_root, defs, errors):
    for key, value in place.items():
        if key in _ANNOTATIONS or (is_root and key in _ROOT_ANNOTATIONS):
            continue
        check = _CHECKS.get(key)
        if check is None or (key == "$defs" and not is_root):
            errors.append(f"unsupported keyword {key} at {pointer}")
            continue
        if not check(value, place):
            errors.append(f"bad {key} at {pointer}")
            continue
        if key == "$ref" and value[len(_REF_PREFIX):] not in defs:
            errors.append(f"unresolved {value} at {pointer}")
        for sub, sub_pointer in _subschemas(pointer, key, value):
            _walk(sub, sub_pointer, False, defs, errors)


def _next_places(place, defs):
    out = []
    ref = place.get("$ref")
    if isinstance(ref, str) and ref.startswith(_REF_PREFIX):
        target = defs.get(ref[len(_REF_PREFIX):])
        if isinstance(target, dict):
            out.append(target)
    options = place.get("anyOf")
    if isinstance(options, list):
        out.extend(o for o in options if isinstance(o, dict))
    return out


def _leads_back(start, defs):
    stack = [start]
    seen = set()
    while stack:
        for nxt in _next_places(stack.pop(), defs):
            if nxt is start:
                return True
            if id(nxt) not in seen:
                seen.add(id(nxt))
                stack.append(nxt)
    return False


def _load(asset_file):
    data = asset_file.read_bytes()
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return None, ["parse error: not UTF-8"]
    try:
        schema = json.loads(text)
    except json.JSONDecodeError as e:
        return None, [f"parse error: line {e.lineno}: {e.msg}"]
    if not isinstance(schema, dict):
        return None, ["schema must be an object"]
    defs = schema.get("$defs")
    if not isinstance(defs, dict):
        defs = {}
    errors = []
    _walk(schema, "/", True, defs, errors)
    for name, definition in defs.items():
        if isinstance(definition, dict) and _leads_back(definition, defs):
            errors.append(f"ref cycle at /$defs/{name}")
    return schema, errors


def layout_errors(asset_file):
    return _load(asset_file)[1]


# --------------------------------------------------------------- surface


def surface(asset_file):
    schema, errors = _load(asset_file)
    if errors:
        return {"names": []}
    names = list(schema.get("properties", {}))
    names += [f"$defs/{name}" for name in schema.get("$defs", {})]
    return {"names": sorted(names)}


def provision(repo_root):
    return {"ok": True, "reason": "", "versions": {}, "lockfile_sha256": None}


# ------------------------------------------------------------ validation


def _validate(schema, instance, pointer, defs):
    if "$ref" in schema:
        return _validate(defs[schema["$ref"][len(_REF_PREFIX):]], instance, pointer, defs)
    if "type" in schema:
        types = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
        if not any(_HAS_TYPE[t](instance) for t in types):
            return [f"{pointer}: expected {' or '.join(types)}"]
    errors = []
    if "enum" in schema and not any(_json_equal(v, instance) for v in schema["enum"]):
        errors.append(f"{pointer}: not allowed: {json.dumps(instance)}")
    if "const" in schema and not _json_equal(schema["const"], instance):
        errors.append(f"{pointer}: not allowed: {json.dumps(instance)}")
    if _is_number(instance):
        if "minimum" in schema and instance < schema["minimum"]:
            errors.append(f"{pointer}: below {json.dumps(schema['minimum'])}")
        if "maximum" in schema and instance > schema["maximum"]:
            errors.append(f"{pointer}: above {json.dumps(schema['maximum'])}")
    if isinstance(instance, str):
        if "minLength" in schema and len(instance) < schema["minLength"]:
            errors.append(f"{pointer}: shorter than {schema['minLength']}")
        if "pattern" in schema and re.search(schema["pattern"], instance) is None:
            errors.append(f"{pointer}: does not match {schema['pattern']}")
    if "anyOf" in schema and all(
        _validate(option, instance, pointer, defs) for option in schema["anyOf"]
    ):
        errors.append(f"{pointer}: matches no option")
    if isinstance(instance, dict):
        props = schema.get("properties", {})
        for name in schema.get("required", []):
            if name not in instance:
                errors.append(f"{pointer}: missing {name}")
        extra = schema.get("additionalProperties", True)
        for key, value in instance.items():
            if key in props:
                errors += _validate(props[key], value, _child(pointer, key), defs)
            elif isinstance(extra, dict):
                errors += _validate(extra, value, _child(pointer, key), defs)
            elif extra is False:
                errors.append(f"{pointer}: unexpected {key}")
    if isinstance(instance, list):
        if "minItems" in schema and len(instance) < schema["minItems"]:
            errors.append(f"{pointer}: fewer than {schema['minItems']} items")
        if "items" in schema:
            for i, item in enumerate(instance):
                errors += _validate(schema["items"], item, _child(pointer, str(i)), defs)
    return errors


def asset_runner(asset_file):
    def run(entry, args):
        if entry != "validate":
            raise AssetError(f"no entry {entry}")
        if (
            not isinstance(args, list)
            or len(args) not in (1, 2)
            or (len(args) == 2 and not isinstance(args[1], str))
        ):
            raise AssetError("validate takes [instance] or [instance, definition]")
        schema, errors = _load(asset_file)
        if errors:
            raise AssetError(f"invalid layout: {errors[0]}")
        defs = schema.get("$defs", {})
        target = schema
        if len(args) == 2:
            if args[1] not in defs:
                raise AssetError(f"no definition {args[1]}")
            target = defs[args[1]]
        return _validate(target, args[0], "/", defs)

    return run


# -------------------------------------------------------------- strength


def _delete(place, key):
    del place[key]


def _set(place, key, value):
    place[key] = value


def _remove_property(place, name):
    del place["properties"][name]
    required = place.get("required", [])
    if name in required:
        required.remove(name)


def _remove_option(place, index):
    options = place["anyOf"]
    if len(options) == 2:
        other = options[1 - index]
        del place["anyOf"]
        place.update(other)
    else:
        del options[index]


def _own_sites(place, pointer, out):
    def add(edit, fn):
        out.append((f"{pointer}: {edit}", fn))

    kind = place.get("type")
    if isinstance(kind, str) and kind != "null":
        add("type widened to null", functools.partial(_set, place, "type", [kind, "null"]))
    if isinstance(kind, list):
        member = "null" if "null" in kind else kind[-1]
        rest = [t for t in kind if t != member]
        add(
            f"type loses {member}",
            functools.partial(_set, place, "type", rest[0] if len(rest) == 1 else rest),
        )
    if "const" in place:
        add("const removed", functools.partial(_delete, place, "const"))
    if "enum" in place:
        enum = place["enum"]
        if len(enum) == 1:
            add("enum removed", functools.partial(_delete, place, "enum"))
        else:
            add(f"enum loses {json.dumps(enum[-1])}", enum.pop)
    for key in ("minimum", "maximum", "minLength", "pattern", "minItems"):
        if key in place:
            add(f"{key} removed", functools.partial(_delete, place, key))
    if place.get("additionalProperties") is False:
        add(
            "additionalProperties set to true",
            functools.partial(_set, place, "additionalProperties", True),
        )
    for name in place.get("required", []):
        add(f"required {name} removed", functools.partial(place["required"].remove, name))
    for name in place.get("properties", {}):
        add(f"property {name} removed", functools.partial(_remove_property, place, name))
    if "items" in place:
        add("items removed", functools.partial(_delete, place, "items"))
    for i in range(len(place.get("anyOf", []))):
        add(f"anyOf option {i} removed", functools.partial(_remove_option, place, i))


def _place_sites(place, pointer, out):
    if "$ref" not in place:
        _own_sites(place, pointer, out)
    for key, value in place.items():
        if key != "$defs":
            for sub, sub_pointer in _subschemas(pointer, key, value):
                _place_sites(sub, sub_pointer, out)


def _sites(schema):
    out = []
    _place_sites(schema, "/", out)
    for sub, sub_pointer in _subschemas("/", "$defs", schema.get("$defs", {})):
        _place_sites(sub, sub_pointer, out)
    return out


def strength_sites(asset_file):
    schema, errors = _load(asset_file)
    if errors:
        return []
    return [{"description": description} for description, _ in _sites(schema)]


def apply_site(asset_file, site):
    schema, errors = _load(asset_file)
    if errors:
        raise ValueError(f"invalid layout: {errors[0]}")
    for description, edit in _sites(schema):
        if description == site["description"]:
            edit()
            asset_file.write_text(json.dumps(schema, indent=2) + "\n", encoding="utf-8")
            return
    raise ValueError(f"no site {site['description']}")


# -------------------------------------------------------------- guidance

_GENERATOR_GUIDANCE = """Write the schema as JSON indented by two spaces, using only these
keywords: `type`, `properties`, `required`, `additionalProperties`,
`items`, `minItems`, `enum`, `const`, `minimum`, `maximum`,
`minLength`, `pattern` (Python `re`, matched with `re.search`, written
exactly as the interface gives it), `anyOf`, `$ref` (only `#/$defs/<name>`), `$defs`
(at the root only), and the annotations `title`, `description`,
`$comment`, `$schema` and `$id`. Every object schema states
`additionalProperties` and lists every property it allows; every
property has a `description`. Use `["<type>", "null"]` only where the
interface says a value may be null, `$defs` exactly for the definitions the
interface names, and `enum` for
every closed set of strings the interface lists."""

_TEST_AUTHOR_GUIDANCE = """Call the schema only through the `asset_runner` fixture:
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
keys: a test that passes because a key is present checks nothing."""


def guidance():
    return {"generator": _GENERATOR_GUIDANCE, "test_author": _TEST_AUTHOR_GUIDANCE}
