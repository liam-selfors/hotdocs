"""Generator: one model call per invocation, producing gen/<component>/ from a SpecBundle."""
import hashlib
import importlib.util
import json
import re
import sys
import tempfile
import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

GATE_VERSION = "generator@3.2.0"
PROMPT_VERSION = "v12"

_HINT_ATTR = "_generator_hint_mode"

_TEMPLATE = """You are generating the complete source for one component of a spec-driven pipeline, to be written under gen/{slug}/, from the spec bundle sections below.

PROMPT_VERSION: {version}

Reply format: wrap each file's content exactly as a line holding the begin marker below (with the file's path relative to gen/{slug}/ in place of the placeholder), then the complete, exact file content, then a line holding the end marker below. After the last file, end your reply with a line holding the end-of-reply marker below. Text outside the blocks is ignored.

-----BEGIN FILE {nonce}: <path relative to gen/{slug}/>-----
<the complete, exact file content, verbatim>
-----END FILE {nonce}-----

-----END REPLY {nonce}-----

Rules:
- Construct your answer from exactly the sections given below.
- Implement exactly what the spec requires and nothing more: no validation, fallback, option, or error path that the SPEC, INTERFACE and CONSTRAINTS sections do not call for. A branch no acceptance criterion reaches is untested and is rejected by mutation testing.
- Lay out your output as either a flat {module}.py module or a {module}/ package (with __init__.py) directly under gen/{slug}/ -- never a deeper layout (e.g. a src/ subdirectory) and never a separately-installed distribution.
- Also write each declared asset file: {assets}. Write no other non-.py file.
- If your own generated code dynamically loads a dependency module at runtime -- a bare `import <module_name>`, a `sys.modules` lookup keyed on that bare name, or a path relative to your own `__file__` -- it MUST instead resolve that dependency from the `repo_root` parameter your own function was actually called with, joined to the module path the dependency usage gives for it: `gen/<dep-slug>/`, or a sealed dependency's own `source_path`. Only when that directory does not exist under `repo_root`, fall back to the same path under the tool root: the parent of the nearest directory named `gen` above your own module's `__file__`. Never trust a stale bare-named `sys.modules` entry.
- If your own generated code loads a module from a file path at runtime, register the loaded module in sys.modules under its load-time name BEFORE exec_module.
- Any value you read from a dependency call -- including the dependency function's own top-level return value -- MUST use dual dict-or-attribute access, never a bare `.attr` access alone: a dependency may return either a dict or an object.

## component_id
{component_id}"""

_USAGE_SENTENCE = (
    "Real, importable symbols from each dependency's actual current code -- "
    "distinct from DEPENDENCY INTERFACES, not acceptance-test content."
)
_HINT_SENTENCE = (
    "The component's current code, as context only -- distinct from the spec "
    "bundle sections above, which govern wherever the two differ."
)
_RETRY_SENTENCE = "These requirement ids failed on a prior attempt; make sure your code satisfies each:"


@dataclass
class GenerationResult:
    component_id: str
    spec_bundle_hash: str
    model: str
    prompt_version: str
    cache_hit: bool
    files: dict
    model_call_error: Optional[dict]
    refused: Optional[str]
    retry_feedback: Optional[list]
    mode: str = "single"
    transcript_sha256: Optional[str] = None
    turns: int = 1
    tool_calls: int = 0
    isolation: object = None


def _get(obj, key):
    if isinstance(obj, Mapping):
        return obj.get(key)
    return getattr(obj, key, None)


def _root(repo_root):
    return Path.cwd() if repo_root is None else Path(repo_root)


def _slug(component_id):
    return re.sub(r"^comp-", "", component_id)


def _module_name(component_id):
    return _slug(component_id).replace("-", "_")


def _tool_root():
    here = Path(__file__).resolve()
    return next(p.parent for p in here.parents if p.name == "gen")


def _load_file(name, path, search=None):
    spec = importlib.util.spec_from_file_location(name, str(path), submodule_search_locations=search)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _load_dependency(root, dep_slug, module):
    base = root / "gen" / dep_slug
    if not base.is_dir():
        base = _tool_root() / "gen" / dep_slug
    flat = base / f"{module}.py"
    if flat.is_file():
        return _load_file(module, flat)
    return _load_file(module, base / module / "__init__.py", [str(base / module)])


def _load_adapter(root, kind):
    module = "kind_" + kind.replace("-", "_")
    rel = Path("gen") / f"kind-{kind}" / f"{module}.py"
    for base in (root, _tool_root()):
        if (base / rel).is_file():
            return _load_file(f"_generator_adapter_{module}_{uuid.uuid4().hex}", base / rel)
    return None


def _frontmatter(root, slug):
    path = root / "specs" / "components" / slug / "component.md"
    if not path.is_file():
        return []
    lines = path.read_text(encoding="utf-8").splitlines()
    end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), len(lines))
    return lines[1:end]


def _fm_value(lines, key):
    for line in lines:
        name, sep, value = line.partition(":")
        if sep and name.strip() == key:
            return value.strip()
    return None


def _declared_assets(root, slug):
    for line in _frontmatter(root, slug):
        if line.startswith("assets:"):
            inner = line[line.index("[") + 1:line.index("]")]
            items = [item.strip() for item in inner.split(",") if item.strip()]
            return [tuple(part.strip() for part in item.split(":", 1)) for item in items]
    return []


def _asset_kinds(assets):
    kinds = ["python"]
    for kind, _ in assets:
        if kind not in kinds:
            kinds.append(kind)
    return kinds


def _write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as handle:
        handle.write(content)


def check_write_allowed(bundle, repo_root=None):
    root = _root(repo_root)
    slug = _slug(_get(bundle, "component_id"))
    if _fm_value(_frontmatter(root, slug), "sealed") == "true":
        return "sealed-component"
    overrides = root / "gen" / slug / ".overrides.json"
    if overrides.is_file():
        data = json.loads(overrides.read_text(encoding="utf-8"))
        pinned = data.get("files", data) if isinstance(data, dict) else data
        if pinned:
            return "pinned-override"
    return None


def _render_mapping(mapping):
    if not mapping:
        return "(none)"
    return "\n\n".join(f"### {key}\n{mapping[key]}" for key in sorted(mapping))


def render_prompt_sections(bundle, retry_feedback=None):
    sections = [
        ("SPEC", _get(bundle, "spec")),
        ("INTERFACE", _get(bundle, "interface")),
        ("CONSTRAINTS", _get(bundle, "constraints")),
        ("DEPENDENCY INTERFACES", _render_mapping(_get(bundle, "dependency_interfaces"))),
        ("DEPENDENCY CONTEXT", _render_mapping(_get(bundle, "dependency_context"))),
        ("VARS", _render_mapping(_get(bundle, "vars"))),
        ("GLOSSARY", _get(bundle, "glossary")),
    ]
    usage = {key: value for key, value in _get(bundle, "dependency_usage").items() if value}
    if usage:
        sections.append(("DEPENDENCY USAGE", _USAGE_SENTENCE + "\n\n" + _render_mapping(usage)))
    hint = _get(bundle, "hint_code")
    if hint is not None:
        files = "\n\n".join(
            f"--- hint file: {path} ---\n{hint[path]}\n--- end hint file: {path} ---"
            for path in sorted(hint)
        )
        sections.append(("HINT_CODE", _HINT_SENTENCE + "\n\n" + files))
    if retry_feedback:
        lines = "\n".join(f"- {rid}" for rid in retry_feedback)
        sections.append(("RETRY_FEEDBACK", _RETRY_SENTENCE + "\n" + lines))
    return sections


def _render_prompt(bundle, retry_feedback, nonce, assets):
    component_id = _get(bundle, "component_id")
    head = _TEMPLATE.format(
        slug=_slug(component_id),
        version=PROMPT_VERSION,
        nonce=nonce,
        module=_module_name(component_id),
        assets=", ".join(path for _, path in assets) or "(none)",
        component_id=component_id,
    )
    body = "\n\n".join(f"## {title}\n{text}" for title, text in render_prompt_sections(bundle, retry_feedback))
    return head + "\n\n" + body


def _parse_reply(text, nonce):
    begin = re.compile(r"-----BEGIN FILE " + re.escape(nonce) + r": (.*)-----")
    end_file = f"-----END FILE {nonce}-----"
    end_reply = f"-----END REPLY {nonce}-----"
    files = {}
    current = None
    content = []
    saw_end = False
    for line in text.splitlines(keepends=True):
        bare = line.rstrip("\r\n")
        if current is None:
            match = begin.fullmatch(bare)
            if match:
                current = match.group(1).strip()
                content = []
            elif bare == end_reply:
                saw_end = True
        elif bare == end_file:
            files[current] = "".join(content)
            current = None
        else:
            content.append(line)
    return files, current, saw_end


def _strip_prefix(path, slug):
    for prefix in (f"gen/{slug}/", f"{slug}/"):
        if path.startswith(prefix):
            return path[len(prefix):]
    return path


def _empty_message(text):
    if not text.strip():
        return "the model reply was empty"
    message = "the model reply contained no files; it began:\n" + text[:4000]
    if len(text) > 4000:
        message += f"\n[{len(text) - 4000} more characters]"
    return message


def _cache_key(cache, spec_bundle_hash, retry_feedback, model):
    digest = hashlib.sha256(
        json.dumps(sorted(retry_feedback or []), sort_keys=True).encode("utf-8")
    ).hexdigest()
    return cache.CacheKey(
        spec_bundle_hash=spec_bundle_hash,
        gate_inputs_hash="sha256:" + digest,
        gate_version=GATE_VERSION,
        model_pin=model,
    )


def write_files(component_id, files, repo_root=None):
    base = _root(repo_root) / "gen" / _slug(component_id)
    for path, content in files.items():
        _write(base / path, content)


def check_asset_environment(component_id, repo_root=None):
    root = _root(repo_root)
    for kind in _asset_kinds(_declared_assets(root, _slug(component_id))):
        adapter = _load_adapter(root, kind)
        if adapter is None:
            return ("environment", [f"unknown asset kind: {kind}"])
        report = adapter.provision(root)
        if not _get(report, "ok"):
            return ("environment", [_get(report, "reason")])
    return (None, [])


def check_assets(component_id, files, repo_root=None):
    root = _root(repo_root)
    assets = _declared_assets(root, _slug(component_id))
    adapters = {}
    for kind in _asset_kinds(assets):
        adapter = _load_adapter(root, kind)
        if adapter is None:
            return ("environment", [f"unknown asset kind: {kind}"])
        adapters[kind] = adapter
    missing = [f"missing asset: {path}" for _, path in assets if path not in files]
    if missing:
        return ("missing_asset", missing)
    declared = {path for _, path in assets}
    undeclared = [
        f"undeclared file: {path}"
        for path in sorted(files)
        if not path.endswith(".py") and path not in declared
    ]
    if undeclared:
        return ("malformed_layout", undeclared)
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        errors = []
        for kind, path in assets:
            target = tmp_dir / "assets" / path
            _write(target, files[path])
            errors += [f"{path}: {message}" for message in adapters[kind].layout_errors(target)]
        if errors:
            return ("malformed_layout", errors)
        code_dir = tmp_dir / "code"
        code_dir.mkdir()
        for path, content in files.items():
            if path.endswith(".py"):
                _write(code_dir / path, content)
        errors = list(adapters["python"].layout_errors(code_dir))
        if errors:
            return ("malformed_layout", errors)
    return (None, [])


def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):
    root = _root(repo_root)
    component_id = _get(bundle, "component_id")
    slug = _slug(component_id)
    hint = _get(bundle, "hint_code") is not None

    def make(**overrides):
        values = dict(
            component_id=component_id,
            spec_bundle_hash=_get(bundle, "spec_bundle_hash"),
            model=model,
            prompt_version=PROMPT_VERSION,
            cache_hit=False,
            files={},
            model_call_error=None,
            refused=None,
            retry_feedback=retry_feedback,
        )
        values.update(overrides)
        result = GenerationResult(**values)
        setattr(result, _HINT_ATTR, hint)
        return result

    def error(category, message):
        return make(model_call_error={"category": category, "message": message})

    refusal = check_write_allowed(bundle, repo_root)
    if refusal:
        return make(refused=refusal)

    cache = _load_dependency(root, "cache-manager", "cache_manager")
    key = _cache_key(cache, _get(bundle, "spec_bundle_hash"), retry_feedback, model)
    hit = cache.get(key, repo_root=repo_root)
    if not isinstance(hit, cache.Miss):
        files = dict(_get(_get(hit, "payload"), "files"))
        if not hint:
            write_files(component_id, files, repo_root)
        return make(cache_hit=True, files=files)

    category, messages = check_asset_environment(component_id, repo_root)
    if category:
        return error(category, "\n".join(messages))

    nonce = uuid.uuid4().hex
    prompt = _render_prompt(bundle, retry_feedback, nonce, _declared_assets(root, slug))
    endpoint = _load_dependency(root, "llm-endpoint", "llm_endpoint")
    response = endpoint.complete(prompt, model, backend=llm_backend)
    call_error = _get(response, "model_call_error")
    if call_error:
        return error(_get(call_error, "category"), _get(call_error, "message"))

    text = _get(response, "text")
    parsed, open_path, saw_end = _parse_reply(text, nonce)
    if not parsed and open_path is None:
        return error("empty_response", _empty_message(text))
    if open_path is not None:
        return error("truncated_response", f"the model reply was cut off: no END FILE line for {open_path}")
    if not saw_end:
        return error(
            "truncated_response",
            f"the model reply was cut off: the end marker -----END REPLY {nonce}----- is missing",
        )
    files = {_strip_prefix(path, slug): content for path, content in parsed.items()}
    module = _module_name(component_id)
    if f"{module}.py" not in files and f"{module}/__init__.py" not in files:
        return error("missing_module", f"the reply wrote neither {module}.py nor {module}/__init__.py")
    category, messages = check_assets(component_id, files, repo_root)
    if category:
        return error(category, "\n".join(messages))
    if not hint:
        write_files(component_id, files, repo_root)
    return make(files=files)


def commit_cache(result, repo_root=None):
    files = _get(result, "files")
    if not files or _get(result, "model_call_error") or _get(result, "refused") or getattr(result, _HINT_ATTR, False):
        return
    cache = _load_dependency(_root(repo_root), "cache-manager", "cache_manager")
    key = _cache_key(cache, _get(result, "spec_bundle_hash"), _get(result, "retry_feedback"), _get(result, "model"))
    payload = {
        "component_id": _get(result, "component_id"),
        "model": _get(result, "model"),
        "prompt_version": _get(result, "prompt_version"),
        "files": dict(files),
    }
    cache.put(
        key,
        cache.CachedResult(gate_type="generator", payload=payload, stored_at=cache.now_iso()),
        repo_root=repo_root,
    )
