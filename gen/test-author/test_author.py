"""Test Author: authors the test code for one generated-test criterion."""

import dataclasses
import hashlib
import importlib.util
import json
import re
import secrets
import sys
from dataclasses import dataclass, field as dc_field
from pathlib import Path

GATE_VERSION = "generated_test@3.0.0"
PROMPT_VERSION = "v12"

USAGE = (
    "usage: hotdocs author-test <component-id> <criterion-id> --model=<model-id> "
    "[--seed=<n>] [--repo-root=<dir>] [--format=json|text]"
)

HEADER_PREFIX = "# hotdocs-criterion:"


@dataclass
class TestAuthoringResult:
    component_id: str
    criterion_id: str
    model: str
    seed: int
    prompt_version: str
    cache_hit: bool
    file: dict = None
    model_call_error: dict = None
    repair_attempts: int = 0
    probe_findings: list = dc_field(default_factory=list)


BLOCK_010 = """\
The component under test itself needs no custom loader: a plain `import @MODULE@`.
Its own dependencies are resolved differently. No dependency is statically importable: each is loaded at runtime from `<repo_root>/gen/<dependency-slug>/<module_name>.py` (flat) or `<repo_root>/gen/<dependency-slug>/<module_name>/__init__.py` (package), else from the tool's own copy, so omitting one never makes it missing.
A dependency is never interceptable by name-based `sys.modules` injection or `mock.patch`.
To fake a dependency, write a fake module file under a fresh temporary `repo_root`, always in flat-module shape: `<repo_root>/gen/<dependency-slug>/<module_name>.py`. Every real loader checks flat first.
`module_name` is the slug with hyphens replaced by underscores, never `"__init__"`.
Whenever a test loads a module from a file path itself, it uses exactly this shape, with `sys.modules[module_name] = module` before `spec.loader.exec_module(module)`, which a dataclass needs:

    import importlib.util
    import sys

    def load_module(path, module_name):
        spec = importlib.util.spec_from_file_location(module_name, path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[module_name] = module
        spec.loader.exec_module(module)
        return module"""

BLOCK_011 = """\
Any fake a test writes for a dependency's behavior MUST match that dependency's real, documented call signature and return shape exactly, as its interface above gives them, never invented or simplified.
Given a documented return type with named fields, a fake MUST return every field, never a bare list, string or number in its place, even when the test reads only one field. For a dependency that documents

    bar_get(key: str) -> Entry
    Entry: {"key": str, "value": str, "stored_at": str}

a correct fake is

    def bar_get(key):
        return {"key": key, "value": "v", "stored_at": "2026-01-01T00:00:00Z"}

and a fake whose body is `return "v"` is wrong."""

BLOCK_012 = """\
When a test builds a synthetic spec corpus (a fixture) under a temporary `repo_root`:
- Every frontmatter-bearing document it builds (`component.md`, `specs/vars/VAR-*.md`, `specs/decisions/D<N>.md`) carries `id`, `title`, `status` and `owners`, always, with `status` exactly one of `draft`, `ratified` or `deprecated`.
- A document with `status: ratified` also sets the placeholder `last_ratified_commit: 0000000`.
- Every `requirements/` file of every fixture component has a matching `acceptance/` file with a `Covers:` tag.
- A unit file (`constraints.md`, or anything under `requirements/`, `interface/` or `acceptance/`) carries no frontmatter at all.
- A test MUST NEVER `import yaml` or any other third-party package not already installed: it writes and parses frontmatter as plain text."""

BLOCK_013 = """\
- A fixture component defaults to `sealed: true` with a short, fake `source_path` not under `gen/`, such as `source_path: legacy/foo/`, unless the criterion concerns `realizes` or capability linkage: sealed exempts it from `realizes` and the capability machinery.
- Only a criterion that needs `realizes`-driven behavior has the fixture supply a resolvable `P-<id>`."""

BLOCK_014 = """\
- Every list-valued frontmatter field (`owners`, `depends_on`, `realizes`, `uses_var`) uses YAML flow style, such as `owners: [a, b]`, never block style (`- a` lines), which the frontmatter reader does not read as a list."""

BLOCK_015 = """\
- When the criterion depends on a precondition the target checks with `spec-linter`, the test calls `lint()` on the fixture first and asserts zero hard failures before exercising the behavior under test. The call is exactly `lint(None, repo_root)`: `paths` first and positionally `None`, never one positional argument. Every requirement, guarantee and acceptance file the fixture writes starts with its `# <id>` heading line, then a blank line: a file without it fails lint. When the test spec gives the fixture as code, the test copies that code exactly instead of retyping the files.

    import importlib.util
    import sys
    from pathlib import Path
    import @MODULE@

    gen = next(p for p in Path(@MODULE@.__file__).resolve().parents if p.name == "gen")
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    assert spec_linter.lint(None, repo_root).hard_failures == 0"""

BLOCK_021 = """\
Every field read from a value the target itself returns, not only a faked dependency's data, MUST use dual dict-or-attribute access, never one assumed shape:

    def field(value, name):
        return value[name] if isinstance(value, dict) else getattr(value, name)"""

BLOCK_022 = """\
A test MUST NEVER assert a fake was used by reaching into `sys.modules` under a guessed key: real loaders key modules dynamically, often by `repo_root` or a hash, so any guess is unreliable."""

BLOCK_023 = """\
A test asserting that a wall-clock "own write time" field falls within a `[before, after]` window truncates `before` and `after` to the precision of the field's documented format, such as whole seconds for a `%Y-%m-%dT%H:%M:%SZ` example with no fractional digits (`datetime.now(timezone.utc).replace(microsecond=0)`), never comparing a timestamp truncated on write against microsecond-precision bounds."""

BLOCK_024 = """\
To confirm a fake ran, the fake's own code appends one line per call to a log file at a path the test controls, and the test reads that file; never an in-process, module-level list, since the test cannot reliably find the module object that wrote it.
A test builds the source of any file it writes by concatenating strings, with `repr()` for every value it embeds, never with `str.format`, `%` or an f-string over text that holds braces or percent signs."""

BLOCKS = (
    BLOCK_010, BLOCK_011, BLOCK_012, BLOCK_013, BLOCK_014,
    BLOCK_015, BLOCK_021, BLOCK_022, BLOCK_023, BLOCK_024,
)


def _get(bundle, name, default):
    if isinstance(bundle, dict):
        return bundle.get(name, default)
    return getattr(bundle, name, default)


def _field(value, name):
    if isinstance(value, dict):
        return value.get(name)
    return getattr(value, name, None)


def _tool_root():
    for parent in Path(__file__).resolve().parents:
        if parent.name == "gen":
            return parent.parent
    return None


def _load_dependency(repo_root, slug, module_name):
    base = Path(repo_root) / "gen" / slug
    if not base.is_dir():
        base = _tool_root() / "gen" / slug
    path = base / (module_name + ".py")
    if path.is_file():
        spec = importlib.util.spec_from_file_location(module_name, path)
    else:
        path = base / module_name / "__init__.py"
        spec = importlib.util.spec_from_file_location(
            module_name, path, submodule_search_locations=[str(path.parent)])
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def _criterion_hash(bundle):
    data = {k: _get(bundle, k, "") for k in
            ("criterion_text", "requirement_text", "interface", "glossary", "testing")}
    text = json.dumps(data, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _reply_format(nonce):
    return (
        "## Reply format\n\n"
        "You have no tool or file access: answer from this bundle alone.\n"
        "Reply with the complete test file wrapped exactly as:\n\n"
        "-----BEGIN FILE " + nonce + "-----\n"
        "<the complete, exact test file content, verbatim>\n"
        "-----END FILE " + nonce + "-----\n\n"
        "The two marker lines use exactly this nonce, " + nonce + ". "
        "A test that needs markers in a stand-in model's reply builds them from "
        "the nonce it reads when it runs, never from this one. "
        "Anything outside the markers is discarded."
    )


def _base_prompt(bundle, modules):
    component_id = _get(bundle, "component_id", "")
    criterion_id = _get(bundle, "criterion_id", "")
    parts = [
        "You are writing one pytest test file for acceptance criterion "
        + criterion_id + " of component " + component_id
        + ", from the spec text below alone, never from the component's "
        "implementation, which you are not shown.",
        "The test exercises the component's public interface as described "
        "below and asserts the criterion's Then clause.",
        "You have no tool or file access and must answer from this bundle alone.",
        "## Criterion " + criterion_id + "\n\nCovers: " + _get(bundle, "covers", "")
        + "\n\n" + _get(bundle, "criterion_text", ""),
        "## Covered requirement\n\n" + _get(bundle, "requirement_text", ""),
        "## Interface of the component under test\n\n" + _get(bundle, "interface", ""),
        "## Glossary\n\n" + _get(bundle, "glossary", ""),
    ]
    for dep_id, text in (_get(bundle, "dependency_interfaces", {}) or {}).items():
        parts.append("## Dependency interface: " + dep_id + "\n" + text)
    testing = _get(bundle, "testing", "")
    if testing:
        parts.append("## Test spec\n" + testing)
    parts.append(
        "## Module under test\n\nThe test imports the component under test with:\n\n"
        + "\n".join("import " + name for name in modules)
    )
    module = modules[0]
    parts.append("## Rules\n\n" + "\n\n".join(b.replace("@MODULE@", module) for b in BLOCKS))
    return "\n\n".join(parts)


def _extract(text, nonce):
    match = re.search(
        "-----BEGIN FILE " + nonce + "-----\n(.*?)\n-----END FILE " + nonce + "-----",
        text, re.S)
    return match.group(1) if match else None


def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):
    repo_root = Path(repo_root) if repo_root is not None else Path.cwd()
    component_id = _get(bundle, "component_id", "")
    criterion_id = _get(bundle, "criterion_id", "")
    slug = component_id[len("comp-"):] if component_id.startswith("comp-") else component_id
    module_names = list(_get(bundle, "module_names", None) or [])
    modules = module_names or [slug.replace("-", "_")]
    module_arg = module_names if module_names else modules[0]
    drivers = re.findall(r"^## Test driver: (.+)$", _get(bundle, "testing", "") or "", re.M)

    llm_endpoint = _load_dependency(repo_root, "llm-endpoint", "llm_endpoint")
    test_probe = _load_dependency(repo_root, "test-probe", "test_probe")

    def result(file=None, error=None):
        return TestAuthoringResult(
            component_id=component_id, criterion_id=criterion_id, model=model,
            seed=seed, prompt_version=PROMPT_VERSION, cache_hit=False,
            file=file, model_call_error=error, repair_attempts=repairs,
            probe_findings=findings)

    nonce = secrets.token_hex(16)
    original = _base_prompt(bundle, modules) + "\n\n" + _reply_format(nonce)
    reply = llm_endpoint.complete(original, model, backend=llm_backend)
    repairs = 0
    findings = []
    while True:
        error = _field(reply, "model_call_error")
        if error is not None:
            return result(error=error)
        text = _field(reply, "text")
        content = _extract(text, nonce)
        if content is None:
            failure = {
                "category": "missing_file_markers",
                "message": "model reply held no matching BEGIN/END FILE markers; "
                           "reply began: " + repr(text[:200]),
            }
            feedback = ("Your reply held no BEGIN FILE / END FILE marker pair with the nonce "
                        + nonce + ".")
        else:
            report = test_probe.probe(content, bundle, module_arg, drivers=drivers)
            findings = [{k: _field(f, k) for k in ("kind", "severity", "line", "message")}
                        for f in _field(report, "findings")]
            if _field(report, "ok"):
                body = content
                if body.startswith(HEADER_PREFIX):
                    body = body.partition("\n")[2]
                full = "# hotdocs-criterion: sha256:" + _criterion_hash(bundle) + "\n" + body
                rel = ("verification/" + slug + "/generated-test/test_"
                       + criterion_id.lower().replace("-", "_") + ".py")
                target = repo_root / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(full.encode("utf-8"))
                return result(file={"path": rel, "content": full})
            failure = {
                "category": "test_probe_failed",
                "message": "authored test failed test-probe after "
                           + str(repairs) + " repair attempts",
            }
            lines = [str(f["kind"]) + " (line " + str(f["line"]) + "): " + str(f["message"])
                     for f in findings if f["severity"] == "error"]
            feedback = ("Your test failed its probe. Its full source:\n\n" + content
                        + "\n\nIts error findings:\n" + "\n".join(lines))
        if repairs == 2:
            return result(error=failure)
        repairs += 1
        nonce = secrets.token_hex(16)
        prompt = (original + "\n\n## Repair\n\n" + feedback
                  + "\n\nReply with the complete corrected test file in the same markers, "
                    "with this fresh nonce.\n\n" + _reply_format(nonce))
        reply = llm_endpoint.complete(prompt, model, backend=llm_backend)


def _usage_error(cause):
    print("usage error: " + cause, file=sys.stderr)
    print(USAGE, file=sys.stderr)
    return 2


def main(argv=None):
    if argv is None:
        argv = sys.argv[1:]
    flags = {"--model": None, "--seed": "0", "--repo-root": None, "--format": "text"}
    positionals = []
    i = 0
    while i < len(argv):
        token = argv[i]
        name, eq, value = token.partition("=")
        if name in flags:
            if not eq:
                if i + 1 >= len(argv):
                    return _usage_error(name + " requires a value")
                i += 1
                value = argv[i]
            flags[name] = value
        elif token.startswith("-"):
            return _usage_error("unknown argument " + token)
        else:
            positionals.append(token)
        i += 1
    if len(positionals) != 2:
        return _usage_error("expected <component-id> and <criterion-id>")
    if flags["--model"] is None:
        return _usage_error("missing required --model")
    if flags["--format"] not in ("json", "text"):
        return _usage_error("--format must be json or text")
    if not re.fullmatch(r"-?[0-9]+", flags["--seed"]):
        return _usage_error("--seed must be an integer")
    component_id, criterion_id = positionals
    repo_root = Path(flags["--repo-root"]) if flags["--repo-root"] is not None else Path.cwd()
    try:
        assembler = _load_dependency(repo_root, "spec-bundle-assembler", "spec_bundle_assembler")
        bundle = assembler.assemble_criterion(component_id, criterion_id, repo_root)
    except Exception as exc:
        print(criterion_id + ": cannot build its bundle: " + str(exc), file=sys.stderr)
        return 1
    result = author_test(bundle, flags["--model"], int(flags["--seed"]), repo_root=repo_root)
    error = _field(result, "model_call_error")
    if flags["--format"] == "json":
        data = result if isinstance(result, dict) else dataclasses.asdict(result)
        print(json.dumps(data))
    elif error is None:
        print(criterion_id + ": wrote " + str(_field(_field(result, "file"), "path")))
    else:
        print(criterion_id + ": model_call_error " + str(_field(error, "category"))
              + ": " + str(_field(error, "message")))
    return 0 if error is None else 1
