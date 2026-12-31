"""The single ``hotdocs`` command: routes ``hotdocs <verb> ...`` to the
component that implements the verb."""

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

# (verb words, dir, module, strip, model, summary)
VERB_TABLE = [
    (("lint",), "gen/spec-linter", "spec_linter", 1, "no", "validate the spec corpus"),
    (("impact",), "gen/impact-analyzer", "impact_analyzer", 1, "no", "blast radius of a change"),
    (("assemble",), "gen/spec-bundle-assembler", "spec_bundle_assembler", 1, "no",
     "build a component's spec bundle"),
    (("compile-criteria",), "pipeline/criterion-compiler", "criterion_compiler", 1, "no",
     "compile the compiled criteria"),
    (("author-test",), "gen/test-author", "test_author", 1, "required",
     "write one criterion's test"),
    (("verify-component",), "gen/verifier-orchestrator", "verifier_orchestrator", 1, "no",
     "verify one component"),
    (("generate",), "gen/component-gate-runner", "component_gate_runner", 0, "required",
     "generate and verify a component"),
    (("verify",), "gen/provenance-tracker", "provenance_tracker", 0, "optional",
     "is everything ready"),
    (("track", "feedback"), "gen/provenance-tracker", "provenance_tracker", 0, "no",
     "last failing requirements"),
    (("track", "ui", "build"), "gen/provenance-tracker-ui", "provenance_tracker_ui", 0,
     "optional", "build the readiness page"),
    (("provenance", "check"), "gen/provenance-checker", "provenance_checker", 1, "no",
     "is provenance a hit"),
    (("provenance", "write"), "gen/provenance-writer", "provenance_writer", 0, "no",
     "write a provenance manifest"),
    (("license-scan",), "gen/license-scanner", "license_scanner", 1, "no",
     "license scan one component"),
    (("secret-scan",), "gen/secret-scanner", "secret_scanner", 1, "no", "scan for secrets"),
    (("review-packet", "build"), "gen/review-packet-builder", "review_packet_builder", 0, "no",
     "build a review packet"),
    (("decision-drift",), "gen/decision-drift-detector", "decision_drift_detector", 0, "no",
     "decisions out of step with specs"),
    (("decision-impact",), "gen/decision-drift-detector", "decision_drift_detector", 0, "no",
     "what a decision touches"),
    (("docs-site", "build"), "gen/docs-site-renderer", "docs_site_renderer.cli", 2, "no",
     "render the docs site"),
    (("corpus-graph", "build"), "gen/corpus-graph-builder", "corpus_graph_builder.cli", 1, "no",
     "build the corpus graph"),
    (("assist",), "gen/spec-completeness-assistant", "spec_completeness_assistant", 1,
     "optional", "review a spec change"),
    (("spec", "check"), "gen/spec-reviewer", "spec_reviewer", 2, "optional",
     "check criteria from their test authors' view"),
    (("decision", "new"), "gen/spec-scaffolder", "spec_scaffolder", 0, "no",
     "draft the next decision record"),
    (("decision", "ratify"), "gen/spec-scaffolder", "spec_scaffolder", 0, "no",
     "ratify a decision record"),
    (("decision", "record-commit"), "gen/spec-scaffolder", "spec_scaffolder", 0, "no",
     "record the commit that landed a decision"),
    (("component", "new"), "gen/spec-scaffolder", "spec_scaffolder", 0, "no",
     "lay out a new component"),
    (("kind", "new"), "gen/spec-scaffolder", "spec_scaffolder", 0, "no",
     "scaffold a new asset kind"),
    (("capability", "new"), "gen/spec-scaffolder", "spec_scaffolder", 0, "no",
     "lay out a new capability"),
    (("upstream", "sync"), "gen/upstream-linker", "upstream_linker", 0, "no",
     "write upstream shims and build the environment"),
    (("init",), "gen/hotdocs-init", "hotdocs_init", 1, "no", "set up a new project"),
]

USAGE = "usage: hotdocs <verb words> [args...]"
_CONFIG_VAR = "VAR_HOTDOCS_CONFIG"


class _UsageError(Exception):
    pass


def _default_tool_root():
    here = os.path.dirname(os.path.abspath(__file__))
    while os.path.basename(here) != "gen":
        here = os.path.dirname(here)
    return os.path.dirname(here)


def _tool_version(tool_root):
    try:
        with open(os.path.join(tool_root, "pyproject.toml"), "rb") as f:
            version = tomllib.load(f)["project"]["version"]
    except Exception:
        return "unknown"
    if isinstance(version, str) and version:
        return version
    return "unknown"


def _get(obj, key):
    if isinstance(obj, dict):
        return obj.get(key)
    return getattr(obj, key, None)


def _verb_lines():
    width = max(len(" ".join(row[0])) for row in VERB_TABLE)
    return ["  %s  %s" % (" ".join(row[0]).ljust(width), row[5]) for row in VERB_TABLE]


def _match(argv):
    best = None
    for row in VERB_TABLE:
        words = row[0]
        if tuple(argv[:len(words)]) == words and (best is None or len(words) > len(best[0])):
            best = row
    return best


def _base(root, tool_root, directory):
    under_repo = os.path.join(root, directory)
    if os.path.isdir(under_repo):
        return under_repo
    return os.path.join(tool_root, directory)


def _resolve_file(base, module):
    stem = os.path.join(base, *module.split("."))
    if os.path.isfile(stem + ".py"):
        return stem + ".py"
    if os.path.isfile(os.path.join(stem, "__init__.py")):
        return os.path.join(stem, "__init__.py")
    return None


def _unique_name(root, module):
    digest = hashlib.sha256(os.fspath(root).encode("utf-8")).hexdigest()[:16]
    return "_hotdocs_cli_%s_%s" % (digest, module.replace(".", "_"))


def _purge(prefix):
    for key in list(sys.modules):
        if key == prefix or key.startswith(prefix + "."):
            del sys.modules[key]


def _load_file(name, path):
    if os.path.basename(path) == "__init__.py":
        spec = importlib.util.spec_from_file_location(
            name, path, submodule_search_locations=[os.path.dirname(path)])
    else:
        spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def _repo_root_arg(rest):
    for i, tok in enumerate(rest):
        if tok.startswith("--repo-root="):
            return tok[len("--repo-root="):]
        if tok == "--repo-root" and i + 1 < len(rest):
            return rest[i + 1]
    return None


def _settle_model(kind, rest, root, tool_root):
    out = []
    given = False
    bare = False
    n = len(rest)
    i = 0
    while i < n:
        tok = rest[i]
        if tok == "--model" and (i + 1 >= n or rest[i + 1].startswith("--")):
            bare = True
            i += 1
            continue
        if tok == "--model":
            value = rest[i + 1]
            out.extend([tok, value])
            i += 2
        elif tok.startswith("--model="):
            value = tok[len("--model="):]
            out.append(tok)
            i += 1
        else:
            out.append(tok)
            i += 1
            continue
        if not value.strip() or value.startswith("-"):
            raise _UsageError("--model needs a model id, not %r" % (value,))
        given = True

    if "--no-model" in out:
        return [tok for tok in out if tok != "--no-model"], []
    if given:
        return out, []

    llm_base = _base(root, tool_root, "gen/llm-endpoint")
    llm_path = _resolve_file(llm_base, "llm_endpoint")
    name = _unique_name(root, "llm_endpoint")
    error = None
    config = None
    try:
        llm = _load_file(name, llm_path)
        try:
            config = llm.load_config(Path(root) / "hotdocs.toml")
        except ValueError as exc:
            error = exc
    finally:
        _purge(name)

    if config is not None and _get(config, "model") is not None:
        model_string = "%s:%s" % (_get(config, "provider"), _get(config, "model"))
        if kind == "optional":
            print("hotdocs: using model %s from hotdocs.toml (pass --no-model to skip)"
                  % model_string, file=sys.stderr)
        return out, ["--model=" + model_string]

    if error is not None:
        print(str(error), file=sys.stderr)
    if bare:
        raise _UsageError("--model has no value, and hotdocs.toml sets no model")
    if kind == "required" and error is None and "--reverify-only" not in rest:
        print("hotdocs: no model: pass --model=<provider>:<model>, or set model in the "
              "[llm] table of hotdocs.toml", file=sys.stderr)
    return out, []


def _invoke(fn, tokens, kwargs):
    try:
        rc = fn(tokens, **kwargs)
    except SystemExit as exc:
        code = exc.code
        if code is None:
            return 0
        return code if isinstance(code, int) else 1
    except Exception as exc:
        if type(exc).__name__ != "ModelResolutionError":
            raise
        print("usage error: %s" % (exc,), file=sys.stderr)
        return 2
    return 0 if rc is None else rc


def _run_component(row, base, path, load_root, tokens, kwargs, attr):
    words, _directory, module, _strip, _model, _summary = row
    dotted = "." in module
    package = module.split(".")[0]
    name = _unique_name(load_root, module)
    if dotted:
        _purge(package)
        sys.path.insert(0, base)
        importlib.invalidate_caches()
    try:
        if dotted:
            mod = importlib.import_module(module)
        else:
            mod = _load_file(name, path)
        fn = getattr(mod, attr, None)
        if fn is None:
            print("hotdocs: %s is not available: %s has no %s"
                  % (" ".join(words), path, attr), file=sys.stderr)
            return 2
        return _invoke(fn, tokens, kwargs)
    finally:
        if dotted:
            sys.path.remove(base)
            _purge(package)
        else:
            _purge(name)


def _dispatch(row, argv, tool_root, input_fn, output_fn, env, cwd):
    words, directory, module, strip, model_kind, summary = row
    rest = argv[len(words):]
    prefix = argv[strip:len(words)]
    is_init = words == ("init",)
    help_mode = "--help" in rest or "-h" in rest

    if is_init:
        root = tool_root
        base = os.path.join(tool_root, directory)
        tokens = argv[strip:]
        kwargs = {"tool_root": tool_root, "input_fn": input_fn, "output_fn": output_fn,
                  "env": env, "cwd": cwd}
        attr = "run"
    else:
        given_root = _repo_root_arg(rest)
        root = os.path.abspath(given_root if given_root is not None else cwd)
        base = _base(root, tool_root, directory)
        appended = [] if given_root is not None else ["--repo-root=" + root]
        injected = []
        if model_kind != "no" and not help_mode:
            try:
                rest, injected = _settle_model(model_kind, rest, root, tool_root)
            except _UsageError as exc:
                print("usage error: %s" % (exc,), file=sys.stderr)
                print("usage: hotdocs %s [args...]" % " ".join(words), file=sys.stderr)
                return 2
        tokens = prefix + rest + appended + injected
        kwargs = {}
        attr = "main"

    path = _resolve_file(base, module)
    if path is None:
        expected = os.path.join(tool_root, directory, *module.split(".")) + ".py"
        print("hotdocs: %s is not available: %s not found" % (" ".join(words), expected),
              file=sys.stderr)
        return 2

    set_var = False
    if not is_init:
        config_path = os.path.join(root, "hotdocs.toml")
        set_var = os.path.isfile(config_path) and _CONFIG_VAR not in os.environ
        if set_var:
            os.environ[_CONFIG_VAR] = config_path

    saved_stderr = sys.stderr
    if help_mode:
        sys.stderr = io.StringIO()
    try:
        rc = _run_component(row, base, path, root, tokens, kwargs, attr)
    finally:
        captured = sys.stderr.getvalue() if help_mode else ""
        sys.stderr = saved_stderr
        if set_var:
            os.environ.pop(_CONFIG_VAR, None)

    if not help_mode:
        return rc
    lines = captured.splitlines()
    if rc == 2 and lines and lines[0].startswith("usage error:"):
        output_fn("hotdocs %s: %s" % (" ".join(words), summary))
        for line in lines[1:]:
            if line:
                output_fn(line)
        return 0
    sys.stderr.write(captured)
    return rc


def _with_signals(fn):
    if threading.current_thread() is not threading.main_thread():
        return fn()
    signums = [getattr(signal, n) for n in ("SIGTERM", "SIGHUP") if hasattr(signal, n)]
    previous = {s: signal.getsignal(s) for s in signums}

    def handler(signum, frame):
        for s in signums:
            signal.signal(s, signal.SIG_IGN)
        raise SystemExit(128 + signum)

    for s in signums:
        signal.signal(s, handler)
    try:
        return fn()
    finally:
        for s, h in previous.items():
            signal.signal(s, h)


def run(argv=None, *, tool_root=None, input_fn=None, output_fn=None, env=None, cwd=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    tool_root = _default_tool_root() if tool_root is None else tool_root
    input_fn = input if input_fn is None else input_fn
    output_fn = print if output_fn is None else output_fn
    env = os.environ if env is None else env
    cwd = os.getcwd() if cwd is None else cwd

    if not argv or argv[0] in ("help", "--help", "-h"):
        output_fn("hotdocs %s" % _tool_version(tool_root))
        output_fn(USAGE)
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

    return _with_signals(
        lambda: _dispatch(row, argv, tool_root, input_fn, output_fn, env, cwd))


def main(argv=None):
    return run(argv)
