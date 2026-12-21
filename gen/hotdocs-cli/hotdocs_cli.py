"""hotdocs: route `hotdocs <verb words> ...` to the component that implements the verb."""

import hashlib
import importlib
import importlib.util
import io
import os
import sys
import tomllib
from pathlib import Path


def _row(words, directory, module, strip, model, summary):
    return {
        "words": tuple(words.split()),
        "dir": directory,
        "module": module,
        "strip": strip,
        "model": model,
        "summary": summary,
    }


VERB_TABLE = [
    _row("lint", "gen/spec-linter", "spec_linter", 1, "no", "validate the spec corpus"),
    _row("impact", "gen/impact-analyzer", "impact_analyzer", 1, "no", "blast radius of a change"),
    _row("assemble", "gen/spec-bundle-assembler", "spec_bundle_assembler", 1, "no",
         "build a component's spec bundle"),
    _row("compile-criteria", "pipeline/criterion-compiler", "criterion_compiler", 1, "no",
         "compile the compiled criteria"),
    _row("author-test", "gen/test-author", "test_author", 1, "required",
         "write one criterion's test"),
    _row("verify-component", "gen/verifier-orchestrator", "verifier_orchestrator", 1, "no",
         "verify one component"),
    _row("generate", "gen/component-gate-runner", "component_gate_runner", 0, "required",
         "generate and verify a component"),
    _row("verify", "gen/provenance-tracker", "provenance_tracker", 0, "optional",
         "is everything ready"),
    _row("track feedback", "gen/provenance-tracker", "provenance_tracker", 0, "no",
         "last failing requirements"),
    _row("track ui build", "gen/provenance-tracker-ui", "provenance_tracker_ui", 0, "optional",
         "build the readiness page"),
    _row("provenance check", "gen/provenance-checker", "provenance_checker", 1, "no",
         "is provenance a hit"),
    _row("provenance write", "gen/provenance-writer", "provenance_writer", 0, "no",
         "write a provenance manifest"),
    _row("license-scan", "gen/license-scanner", "license_scanner", 1, "no",
         "license scan one component"),
    _row("secret-scan", "gen/secret-scanner", "secret_scanner", 1, "no", "scan for secrets"),
    _row("review-packet build", "gen/review-packet-builder", "review_packet_builder", 0, "no",
         "build a review packet"),
    _row("decision-drift", "gen/decision-drift-detector", "decision_drift_detector", 0, "no",
         "decisions out of step with specs"),
    _row("decision-impact", "gen/decision-drift-detector", "decision_drift_detector", 0, "no",
         "what a decision touches"),
    _row("docs-site build", "gen/docs-site-renderer", "docs_site_renderer.cli", 2, "no",
         "render the docs site"),
    _row("corpus-graph build", "gen/corpus-graph-builder", "corpus_graph_builder.cli", 1, "no",
         "build the corpus graph"),
    _row("assist", "gen/spec-completeness-assistant", "spec_completeness_assistant", 1,
         "optional", "review a spec change"),
    _row("spec check", "gen/spec-reviewer", "spec_reviewer", 2, "optional",
         "check criteria from their test authors' view"),
    _row("decision new", "gen/spec-scaffolder", "spec_scaffolder", 0, "no",
         "draft the next decision record"),
    _row("decision ratify", "gen/spec-scaffolder", "spec_scaffolder", 0, "no",
         "ratify a decision record"),
    _row("decision record-commit", "gen/spec-scaffolder", "spec_scaffolder", 0, "no",
         "record the commit that landed a decision"),
    _row("component new", "gen/spec-scaffolder", "spec_scaffolder", 0, "no",
         "lay out a new component"),
    _row("kind new", "gen/spec-scaffolder", "spec_scaffolder", 0, "no",
         "scaffold a new asset kind"),
    _row("capability new", "gen/spec-scaffolder", "spec_scaffolder", 0, "no",
         "lay out a new capability"),
    _row("upstream sync", "gen/upstream-linker", "upstream_linker", 0, "no",
         "write upstream shims and build the environment"),
    _row("init", "gen/hotdocs-init", "hotdocs_init", 1, "no", "set up a new project"),
]

USAGE = "usage: hotdocs <verb words> [args...]"
CONFIG_VAR = "VAR_HOTDOCS_CONFIG"
NO_MODEL_HINT = (
    "hotdocs: no model: pass --model=<provider>:<model>, "
    "or set model in the [llm] table of hotdocs.toml"
)


def _default_tool_root():
    return next(p.parent for p in Path(__file__).resolve().parents if p.name == "gen")


def tool_version(tool_root):
    try:
        with open(os.path.join(os.fspath(tool_root), "pyproject.toml"), "rb") as handle:
            data = tomllib.load(handle)
    except (OSError, ValueError):
        return "unknown"
    project = data.get("project")
    if not isinstance(project, dict):
        return "unknown"
    version = project.get("version")
    if not isinstance(version, str) or not version:
        return "unknown"
    return version


def _verb_lines():
    names = [" ".join(row["words"]) for row in VERB_TABLE]
    width = max(len(name) for name in names)
    return [f"  {name:<{width}}  {row['summary']}" for name, row in zip(names, VERB_TABLE)]


def _match(argv):
    best = None
    for row in VERB_TABLE:
        n = len(row["words"])
        if tuple(argv[:n]) == row["words"] and (best is None or n > len(best["words"])):
            best = row
    return best


def _get(value, key):
    if isinstance(value, dict):
        return value.get(key)
    return getattr(value, key, None)


def _err(line):
    print(line, file=sys.stderr)


def _usage_error(words, cause):
    _err(f"usage error: {cause}")
    _err(f"usage: hotdocs {words} [args...]")
    return 2


def _repo_root_arg(rest):
    for i, tok in enumerate(rest):
        if tok.startswith("--repo-root="):
            return tok[len("--repo-root="):]
        if tok == "--repo-root" and i + 1 < len(rest):
            return rest[i + 1]
    return None


def _root_for(repo_root, tool_root, directory):
    if repo_root is not None and os.path.isdir(os.path.join(repo_root, directory)):
        return repo_root
    return tool_root


def _module_file(base, module):
    rel = module.replace(".", os.sep)
    single = os.path.join(base, rel + ".py")
    if os.path.isfile(single):
        return single
    package = os.path.join(base, rel, "__init__.py")
    if os.path.isfile(package):
        return package
    return None


def _purge(package):
    for key in list(sys.modules):
        if key == package or key.startswith(package + "."):
            del sys.modules[key]


def _with_module(path, module, base, fn):
    if "." in module:
        package = module.split(".")[0]
        _purge(package)
        sys.path.insert(0, base)
        importlib.invalidate_caches()
        try:
            return fn(importlib.import_module(module))
        finally:
            sys.path.remove(base)
            _purge(package)
    digest = hashlib.sha1(os.path.abspath(base).encode("utf-8")).hexdigest()[:16]
    name = f"_hotdocs_cli_{module}_{digest}"
    locations = [os.path.dirname(path)] if os.path.basename(path) == "__init__.py" else None
    spec = importlib.util.spec_from_file_location(
        name, path, submodule_search_locations=locations
    )
    loaded = importlib.util.module_from_spec(spec)
    sys.modules[name] = loaded
    try:
        spec.loader.exec_module(loaded)
        return fn(loaded)
    finally:
        sys.modules.pop(name, None)


def _load_config(repo_root, tool_root):
    directory = "gen/llm-endpoint"
    base = os.path.join(os.fspath(_root_for(repo_root, tool_root, directory)), directory)
    config_path = Path(repo_root) / "hotdocs.toml"
    return _with_module(
        _module_file(base, "llm_endpoint"),
        "llm_endpoint",
        base,
        lambda mod: mod.load_config(config_path),
    )


def _settle_model(row, rest, repo_root, tool_root):
    words = " ".join(row["words"])
    rest = list(rest)
    given = None
    bare = False
    for i, tok in enumerate(rest):
        if tok.startswith("--model="):
            given = tok[len("--model="):]
            break
        if tok == "--model":
            if i + 1 < len(rest) and not rest[i + 1].startswith("--"):
                given = rest[i + 1]
            else:
                bare = True
                del rest[i]
            break
    if given is not None and (not given.strip() or given.startswith("-")):
        return _usage_error(words, f"--model needs a model id, not {given!r}")
    if "--no-model" in rest:
        return [tok for tok in rest if tok != "--no-model"], []
    if given is not None:
        return rest, []
    error = None
    config = None
    try:
        config = _load_config(repo_root, tool_root)
    except ValueError as exc:
        error = exc
    model = None if config is None else _get(config, "model")
    if model is not None:
        model_string = f"{_get(config, 'provider')}:{model}"
        if row["model"] == "optional":
            _err(
                f"hotdocs: using model {model_string} from hotdocs.toml "
                "(pass --no-model to skip)"
            )
        return rest, [f"--model={model_string}"]
    if error is not None:
        _err(str(error))
    if bare:
        return _usage_error(words, "--model has no value, and hotdocs.toml sets no model")
    if row["model"] == "required" and error is None:
        _err(NO_MODEL_HINT)
    return rest, []


def _exit_code(invoke):
    try:
        result = invoke()
    except SystemExit as exc:
        code = exc.code
        if code is None:
            return 0
        return code if isinstance(code, int) else 1
    except Exception as exc:
        if type(exc).__name__ != "ModelResolutionError":
            raise
        _err(f"usage error: {exc}")
        return 2
    return 0 if result is None else result


def _invoke(invoke, row, help_mode, output_fn):
    if not help_mode:
        return _exit_code(invoke)
    real = sys.stderr
    buffer = io.StringIO()
    sys.stderr = buffer
    try:
        code = _exit_code(invoke)
    finally:
        sys.stderr = real
    text = buffer.getvalue()
    lines = text.splitlines()
    if code == 2 and lines and lines[0].startswith("usage error:"):
        output_fn(f"hotdocs {' '.join(row['words'])}: {row['summary']}")
        for line in lines[1:]:
            if line.strip():
                output_fn(line)
        return 0
    sys.stderr.write(text)
    return code


def run(argv=None, *, tool_root=None, input_fn=None, output_fn=None, env=None, cwd=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    tool_root = _default_tool_root() if tool_root is None else tool_root
    input_fn = input if input_fn is None else input_fn
    output_fn = print if output_fn is None else output_fn
    env = os.environ if env is None else env
    cwd = os.getcwd() if cwd is None else cwd

    if not argv or argv[0] in ("help", "--help", "-h"):
        output_fn(f"hotdocs {tool_version(tool_root)}")
        output_fn(USAGE)
        for line in _verb_lines():
            output_fn(line)
        return 0
    if argv[0] == "--version":
        output_fn(f"hotdocs {tool_version(tool_root)}")
        return 0

    row = _match(argv)
    if row is None:
        _err(f"usage error: unknown verb: {argv[0]}")
        for line in _verb_lines():
            _err(line)
        return 2

    words = " ".join(row["words"])
    n = len(row["words"])
    head = argv[row["strip"]:n]
    rest = argv[n:]
    help_mode = "--help" in rest or "-h" in rest
    is_init = row["words"] == ("init",)

    tail = []
    repo_root = None
    if not is_init:
        given_root = _repo_root_arg(rest)
        repo_root = os.path.abspath(cwd if given_root is None else given_root)
        if given_root is None:
            tail.append(f"--repo-root={repo_root}")

    if row["model"] != "no" and not help_mode:
        settled = _settle_model(row, rest, repo_root, tool_root)
        if isinstance(settled, int):
            return settled
        rest, injected = settled
        tail.extend(injected)

    base_root = tool_root if is_init else _root_for(repo_root, tool_root, row["dir"])
    base = os.path.join(os.fspath(base_root), row["dir"])
    path = _module_file(base, row["module"])
    if path is None:
        missing = os.path.join(
            os.fspath(tool_root), row["dir"], row["module"].replace(".", os.sep) + ".py"
        )
        _err(f"hotdocs: {words}: component not found: {missing}")
        return 2

    forwarded = head + rest + tail
    attr = "run" if is_init else "main"

    def call(module):
        entry = getattr(module, attr, None)
        if entry is None:
            _err(f"hotdocs: {words} is not available: {row['module']} has no {attr}")
            return 2
        if is_init:
            def invoke():
                return entry(
                    forwarded,
                    tool_root=tool_root,
                    input_fn=input_fn,
                    output_fn=output_fn,
                    env=env,
                    cwd=cwd,
                )
        else:
            def invoke():
                return entry(forwarded)
        return _invoke(invoke, row, help_mode, output_fn)

    if is_init:
        return _with_module(path, row["module"], base, call)

    config_file = os.path.join(repo_root, "hotdocs.toml")
    previous = os.environ.get(CONFIG_VAR)
    set_var = not previous and os.path.isfile(config_file)
    if set_var:
        os.environ[CONFIG_VAR] = config_file
    try:
        return _with_module(path, row["module"], base, call)
    finally:
        if set_var:
            if previous is None:
                os.environ.pop(CONFIG_VAR, None)
            else:
                os.environ[CONFIG_VAR] = previous


def main(argv=None):
    return run(argv)
