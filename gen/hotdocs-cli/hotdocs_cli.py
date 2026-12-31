"""hotdocs-cli: the single `hotdocs` command, routing `hotdocs <verb> ...`
to the component that implements the verb."""

import contextlib
import hashlib
import importlib
import importlib.util
import io
import os
import signal
import sys
import threading
import tomllib
from pathlib import Path

# (verb words, dir, module, strip, model, summary) -- interface/data/VerbTable.md
_TABLE = [
    ("lint", "gen/spec-linter", "spec_linter", 1, "no", "validate the spec corpus"),
    ("impact", "gen/impact-analyzer", "impact_analyzer", 1, "no", "blast radius of a change"),
    ("assemble", "gen/spec-bundle-assembler", "spec_bundle_assembler", 1, "no",
     "build a component's spec bundle"),
    ("compile-criteria", "pipeline/criterion-compiler", "criterion_compiler", 1, "no",
     "compile the compiled criteria"),
    ("author-test", "gen/test-author", "test_author", 1, "required", "write one criterion's test"),
    ("verify-component", "gen/verifier-orchestrator", "verifier_orchestrator", 1, "no",
     "verify one component"),
    ("generate", "gen/component-gate-runner", "component_gate_runner", 0, "required",
     "generate and verify a component"),
    ("verify", "gen/provenance-tracker", "provenance_tracker", 0, "optional", "is everything ready"),
    ("track feedback", "gen/provenance-tracker", "provenance_tracker", 0, "no",
     "last failing requirements"),
    ("track ui build", "gen/provenance-tracker-ui", "provenance_tracker_ui", 0, "optional",
     "build the readiness page"),
    ("provenance check", "gen/provenance-checker", "provenance_checker", 1, "no",
     "is provenance a hit"),
    ("provenance write", "gen/provenance-writer", "provenance_writer", 0, "no",
     "write a provenance manifest"),
    ("license-scan", "gen/license-scanner", "license_scanner", 1, "no", "license scan one component"),
    ("secret-scan", "gen/secret-scanner", "secret_scanner", 1, "no", "scan for secrets"),
    ("review-packet build", "gen/review-packet-builder", "review_packet_builder", 0, "no",
     "build a review packet"),
    ("decision-drift", "gen/decision-drift-detector", "decision_drift_detector", 0, "no",
     "decisions out of step with specs"),
    ("decision-impact", "gen/decision-drift-detector", "decision_drift_detector", 0, "no",
     "what a decision touches"),
    ("docs-site build", "gen/docs-site-renderer", "docs_site_renderer.cli", 2, "no",
     "render the docs site"),
    ("corpus-graph build", "gen/corpus-graph-builder", "corpus_graph_builder.cli", 1, "no",
     "build the corpus graph"),
    ("assist", "gen/spec-completeness-assistant", "spec_completeness_assistant", 1, "optional",
     "review a spec change"),
    ("spec check", "gen/spec-reviewer", "spec_reviewer", 2, "optional",
     "check criteria from their test authors' view"),
    ("decision new", "gen/spec-scaffolder", "spec_scaffolder", 0, "no",
     "draft the next decision record"),
    ("decision ratify", "gen/spec-scaffolder", "spec_scaffolder", 0, "no",
     "ratify a decision record"),
    ("decision record-commit", "gen/spec-scaffolder", "spec_scaffolder", 0, "no",
     "record the commit that landed a decision"),
    ("component new", "gen/spec-scaffolder", "spec_scaffolder", 0, "no", "lay out a new component"),
    ("kind new", "gen/spec-scaffolder", "spec_scaffolder", 0, "no", "scaffold a new asset kind"),
    ("capability new", "gen/spec-scaffolder", "spec_scaffolder", 0, "no",
     "lay out a new capability"),
    ("upstream sync", "gen/upstream-linker", "upstream_linker", 0, "no",
     "write upstream shims and build the environment"),
    ("init", "gen/hotdocs-init", "hotdocs_init", 1, "no", "set up a new project"),
]

VERBS = [
    {"words": tuple(w.split()), "dir": d, "module": m, "strip": s, "model": mo, "summary": su}
    for (w, d, m, s, mo, su) in _TABLE
]

_USAGE = "usage: hotdocs <verb words> [args...] | hotdocs --help | hotdocs --version"
_LLM_DIR = "gen/llm-endpoint"
_LLM_MODULE = "llm_endpoint"
_CONFIG_VAR = "VAR_HOTDOCS_CONFIG"


class _SignalExit(SystemExit):
    """The SystemExit raised for SIGTERM/SIGHUP (R-CLI-008)."""


def _get(obj, key):
    if isinstance(obj, dict):
        return obj.get(key)
    return getattr(obj, key, None)


def _default_tool_root():
    for parent in Path(os.path.abspath(__file__)).parents:
        if parent.name == "gen":
            return parent.parent


def _tool_version(tool_root):
    try:
        with open(Path(tool_root) / "pyproject.toml", "rb") as handle:
            data = tomllib.load(handle)
    except (OSError, ValueError):
        return "unknown"
    project = data.get("project")
    version = project.get("version") if isinstance(project, dict) else None
    if isinstance(version, str) and version:
        return version
    return "unknown"


def _verb_lines():
    return ["  %-24s  %s" % (" ".join(row["words"]), row["summary"]) for row in VERBS]


def _match(argv):
    best = None
    for row in VERBS:
        n = len(row["words"])
        if tuple(argv[:n]) == row["words"] and (best is None or n > len(best["words"])):
            best = row
    return best


def _base(repo_root, tool_root, directory):
    if (Path(repo_root) / directory).is_dir():
        return Path(repo_root)
    return Path(tool_root)


def _find(base, directory, module):
    rel = module.replace(".", "/")
    single = base / directory / (rel + ".py")
    if single.is_file():
        return single
    package = base / directory / rel / "__init__.py"
    if package.is_file():
        return package
    return None


def _purge(name):
    for key in [k for k in sys.modules if k == name or k.startswith(name + ".")]:
        del sys.modules[key]


@contextlib.contextmanager
def _loaded(base, directory, module, path):
    if "." in module:
        package = module.split(".")[0]
        entry = str(base / directory)
        _purge(package)
        sys.path.insert(0, entry)
        try:
            importlib.invalidate_caches()
            yield importlib.import_module(module)
        finally:
            _purge(package)
            sys.path.remove(entry)
        return
    digest = hashlib.sha256(str(base).encode("utf-8")).hexdigest()[:16]
    name = "_hotdocs_cli_%s_%s" % (digest, module)
    if path.name == "__init__.py":
        spec = importlib.util.spec_from_file_location(
            name, str(path), submodule_search_locations=[str(path.parent)])
    else:
        spec = importlib.util.spec_from_file_location(name, str(path))
    loaded = importlib.util.module_from_spec(spec)
    _purge(name)
    sys.modules[name] = loaded
    try:
        spec.loader.exec_module(loaded)
        yield loaded
    finally:
        _purge(name)


@contextlib.contextmanager
def _config_env(repo_root):
    config = Path(repo_root) / "hotdocs.toml"
    if _CONFIG_VAR in os.environ or not config.is_file():
        yield
        return
    os.environ[_CONFIG_VAR] = str(config)
    try:
        yield
    finally:
        os.environ.pop(_CONFIG_VAR, None)


@contextlib.contextmanager
def _signals():
    signums = [getattr(signal, n) for n in ("SIGTERM", "SIGHUP") if hasattr(signal, n)]
    previous = {s: signal.getsignal(s) for s in signums}

    def handler(signum, frame):
        for s in signums:
            signal.signal(s, signal.SIG_IGN)
        raise _SignalExit(128 + signum)

    for s in signums:
        signal.signal(s, handler)
    try:
        yield
    finally:
        for s in signums:
            signal.signal(s, previous[s])


def _usage_error(verb, cause):
    print("usage error: %s" % cause, file=sys.stderr)
    print("usage: hotdocs %s [args...]" % verb, file=sys.stderr)
    return 2


def _repo_root_arg(rest):
    for i, tok in enumerate(rest):
        if tok.startswith("--repo-root="):
            return tok[len("--repo-root="):]
        if tok == "--repo-root" and i + 1 < len(rest):
            return rest[i + 1]
    return None


def _load_config(repo_root, tool_root):
    base = _base(repo_root, tool_root, _LLM_DIR)
    path = _find(base, _LLM_DIR, _LLM_MODULE)
    with _loaded(base, _LLM_DIR, _LLM_MODULE, path) as endpoint:
        return endpoint.load_config(Path(repo_root) / "hotdocs.toml")


def _settle_model(row, verb, rest, repo_root, tool_root):
    """R-CLI-003: return (remaining tokens, injected tokens) or an exit code."""
    rest = list(rest)
    given = False
    bare = False
    value = None
    for i, tok in enumerate(rest):
        if tok.startswith("--model="):
            value = tok[len("--model="):]
            given = True
            break
        if tok == "--model":
            if i + 1 < len(rest) and not rest[i + 1].startswith("--"):
                value = rest[i + 1]
                given = True
            else:
                del rest[i]
                bare = True
            break
    if given and (not value.strip() or value.startswith("-")):
        return _usage_error(verb, "--model needs a model id, not %r" % (value,))
    if "--no-model" in rest:
        rest.remove("--no-model")
        return rest, []
    if given:
        return rest, []
    failed = False
    try:
        config = _load_config(repo_root, tool_root)
    except ValueError as error:
        print(str(error), file=sys.stderr)
        config = None
        failed = True
    model = None if config is None else _get(config, "model")
    if model is not None:
        model_string = "%s:%s" % (_get(config, "provider"), model)
        if row["model"] == "optional":
            print("hotdocs: using model %s from hotdocs.toml (pass --no-model to skip)"
                  % model_string, file=sys.stderr)
        return rest, ["--model=%s" % model_string]
    if bare:
        return _usage_error(verb, "--model has no value, and hotdocs.toml sets no model")
    if row["model"] == "required" and not failed:
        print("hotdocs: no model: pass --model=<provider>:<model>, or set model in the "
              "[llm] table of hotdocs.toml", file=sys.stderr)
    return rest, []


def _call(call):
    try:
        code = call()
    except _SignalExit:
        raise
    except SystemExit as exit_:
        if exit_.code is None:
            return 0
        if isinstance(exit_.code, int):
            return exit_.code
        return 1
    except Exception as error:
        if type(error).__name__ != "ModelResolutionError":
            raise
        print("usage error: %s" % " ".join(str(error).splitlines()), file=sys.stderr)
        return 2
    if code is None:
        return 0
    return code


def _dispatch(row, argv, tool_root, input_fn, output_fn, env, cwd):
    words = row["words"]
    verb = " ".join(words)
    rest = argv[len(words):]
    head = argv[row["strip"]:len(words)]
    help_mode = "--help" in rest or "-h" in rest
    is_init = words == ("init",)
    extra = []
    if is_init:
        base = Path(tool_root)
        repo_root = None
    else:
        given_root = _repo_root_arg(rest)
        repo_root = os.path.abspath(cwd if given_root is None else given_root)
        base = _base(repo_root, tool_root, row["dir"])
        if given_root is None:
            extra.append("--repo-root=%s" % repo_root)
    path = _find(base, row["dir"], row["module"])
    if path is None:
        missing = Path(tool_root) / row["dir"] / (row["module"].replace(".", "/") + ".py")
        print("hotdocs: %s: component not found: %s" % (verb, missing), file=sys.stderr)
        return 2
    if not help_mode and row["model"] != "no":
        settled = _settle_model(row, verb, rest, repo_root, tool_root)
        if isinstance(settled, int):
            return settled
        rest, injected = settled
        extra.extend(injected)
    forwarded = list(head) + list(rest) + extra
    fname = "run" if is_init else "main"
    env_ctx = contextlib.nullcontext() if is_init else _config_env(repo_root)
    with env_ctx, _loaded(base, row["dir"], row["module"], path) as component:
        fn = getattr(component, fname, None)
        if fn is None:
            print("hotdocs: %s: not available: %s has no %s()" % (verb, path, fname),
                  file=sys.stderr)
            return 2
        if is_init:
            def call():
                return fn(forwarded, tool_root=tool_root, input_fn=input_fn,
                          output_fn=output_fn, env=env, cwd=cwd)
        else:
            def call():
                return fn(forwarded)
        if not help_mode:
            return _call(call)
        captured = io.StringIO()
        with contextlib.redirect_stderr(captured):
            code = _call(call)
    text = captured.getvalue()
    if code == 2 and text.startswith("usage error:"):
        output_fn("hotdocs %s: %s" % (verb, row["summary"]))
        for line in text.splitlines()[1:]:
            if line:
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
        output_fn("hotdocs %s" % _tool_version(tool_root))
        output_fn(_USAGE)
        for line in _verb_lines():
            output_fn(line)
        return 0
    if argv[0] == "--version":
        output_fn("hotdocs %s" % _tool_version(tool_root))
        return 0
    row = _match(argv)
    if row is None:
        print("usage error: unknown verb: %s" % argv[0], file=sys.stderr)
        for line in _verb_lines():
            print(line, file=sys.stderr)
        return 2
    if threading.current_thread() is not threading.main_thread():
        return _dispatch(row, argv, tool_root, input_fn, output_fn, env, cwd)
    with _signals():
        return _dispatch(row, argv, tool_root, input_fn, output_fn, env, cwd)


def main(argv=None):
    return run(argv)
