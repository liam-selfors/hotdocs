"""hotdocs: the single command, routing `hotdocs <verb> ...` to its component."""

import contextlib
import hashlib
import importlib
import importlib.util
import io
import os
import sys
import tomllib
from pathlib import Path

# (verb words, dir, module, strip, model, summary) -- interface/data/VerbTable.md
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
    (("track", "ui", "build"), "gen/provenance-tracker-ui", "provenance_tracker_ui", 0, "optional",
     "build the readiness page"),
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
    (("assist",), "gen/spec-completeness-assistant", "spec_completeness_assistant", 1, "optional",
     "review a spec change"),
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
    (("init",), "gen/hotdocs-init", "hotdocs_init", 1, "no", "set up a new project"),
]

USAGE = "usage: hotdocs <verb words> [args...] | hotdocs [--help | -h | help | --version]"


def _default_tool_root():
    here = Path(os.path.abspath(__file__))
    for parent in here.parents:
        if parent.name == "gen":
            return parent.parent


def _tool_version(tool_root):
    try:
        with open(os.path.join(tool_root, "pyproject.toml"), "rb") as handle:
            data = tomllib.load(handle)
    except (OSError, ValueError):
        return "unknown"
    project = data.get("project")
    if isinstance(project, dict):
        version = project.get("version")
        if isinstance(version, str) and version:
            return version
    return "unknown"


def _verb_lines():
    return [f"  {' '.join(row[0]):<26}{row[5]}" for row in VERB_TABLE]


def _match(argv):
    best = None
    for row in VERB_TABLE:
        words = row[0]
        if tuple(argv[:len(words)]) == words and (best is None or len(words) > len(best[0])):
            best = row
    return best


def _get(obj, key):
    if isinstance(obj, dict):
        return obj.get(key)
    return getattr(obj, key, None)


def _repo_root_arg(tokens):
    for index, token in enumerate(tokens):
        if token.startswith("--repo-root="):
            return token[len("--repo-root="):]
        if token == "--repo-root" and index + 1 < len(tokens):
            return tokens[index + 1]
    return None


def _module_file(base, module):
    rel = module.replace(".", "/")
    flat = base / (rel + ".py")
    if flat.is_file():
        return flat
    package = base / rel / "__init__.py"
    if package.is_file():
        return package
    return None


def _base_dir(repo_root, dir_, tool_root):
    candidate = Path(repo_root) / dir_
    if candidate.is_dir():
        return candidate
    return Path(tool_root) / dir_


def _purge(prefix):
    for key in [k for k in sys.modules if k == prefix or k.startswith(prefix + ".")]:
        del sys.modules[key]


@contextlib.contextmanager
def _loaded(base, module, path):
    if "." in module:
        package = module.split(".")[0]
        entry = str(base)
        _purge(package)
        sys.path.insert(0, entry)
        try:
            yield importlib.import_module(module)
        finally:
            _purge(package)
            sys.path.remove(entry)
    else:
        digest = hashlib.sha256(str(base).encode("utf-8")).hexdigest()[:16]
        name = f"_hotdocs_{module}_{digest}"
        locations = [str(path.parent)] if path.name == "__init__.py" else None
        spec = importlib.util.spec_from_file_location(
            name, str(path), submodule_search_locations=locations)
        loaded = importlib.util.module_from_spec(spec)
        _purge(name)
        sys.modules[name] = loaded
        try:
            spec.loader.exec_module(loaded)
            yield loaded
        finally:
            _purge(name)


def _load_config(repo_root, tool_root):
    base = _base_dir(repo_root, "gen/llm-endpoint", tool_root)
    path = _module_file(base, "llm_endpoint")
    with _loaded(base, "llm_endpoint", path) as endpoint:
        load_config = _get(endpoint, "load_config")
        return load_config(Path(repo_root) / "hotdocs.toml")


def _invoke(row, base, tool_root, entry, call):
    words, dir_, module = row[0], row[1], row[2]
    verb = " ".join(words)
    path = _module_file(base, module)
    if path is None:
        expected = Path(tool_root) / dir_ / (module.replace(".", "/") + ".py")
        print(f"hotdocs: {verb}: component not found: {expected}", file=sys.stderr)
        return 2
    with _loaded(base, module, path) as loaded:
        function = getattr(loaded, entry, None)
        if function is None:
            print(f"hotdocs: {verb} is not available: {path} has no {entry}", file=sys.stderr)
            return 2
        try:
            code = call(function)
        except SystemExit as exit_:
            code = exit_.code
            if code is None:
                return 0
            return code if isinstance(code, int) else 1
        except Exception as error:
            if type(error).__name__ == "ModelResolutionError":
                print(f"usage error: {error}", file=sys.stderr)
                return 2
            raise
    return 0 if code is None else code


def run(argv=None, *, tool_root=None, input_fn=None, output_fn=None, env=None, cwd=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    tool_root = os.fspath(_default_tool_root() if tool_root is None else tool_root)
    input_fn = input if input_fn is None else input_fn
    output_fn = print if output_fn is None else output_fn
    env = os.environ if env is None else env
    cwd = os.getcwd() if cwd is None else cwd

    if not argv or argv[0] in ("help", "--help", "-h"):
        output_fn(f"hotdocs {_tool_version(tool_root)}")
        output_fn(USAGE)
        for line in _verb_lines():
            output_fn(line)
        return 0
    if argv[0] == "--version":
        output_fn(f"hotdocs {_tool_version(tool_root)}")
        return 0

    row = _match(argv)
    if row is None:
        print(f"usage error: unknown verb: {argv[0]}", file=sys.stderr)
        for line in _verb_lines():
            print(line, file=sys.stderr)
        return 2

    words, dir_, _module, strip, model, summary = row
    rest = argv[len(words):]
    forwarded = argv[strip:]
    help_mode = "--help" in rest or "-h" in rest

    if words == ("init",):
        base = Path(tool_root) / dir_

        def dispatch():
            return _invoke(row, base, tool_root, "run", lambda fn: fn(
                forwarded, tool_root=tool_root, input_fn=input_fn,
                output_fn=output_fn, env=env, cwd=cwd))
    else:
        given = _repo_root_arg(rest)
        repo_root = os.path.abspath(cwd if given is None else given)
        if given is None:
            forwarded.append(f"--repo-root={repo_root}")

        if not help_mode and model != "no":
            if "--no-model" in rest:
                forwarded = [token for token in forwarded if token != "--no-model"]
            elif not any(t == "--model" or t.startswith("--model=") for t in rest):
                try:
                    config = _load_config(repo_root, tool_root)
                except ValueError as error:
                    print(str(error), file=sys.stderr)
                else:
                    provider = _get(config, "provider")
                    model_name = _get(config, "model")
                    if provider and model_name:
                        model_string = f"{provider}:{model_name}"
                        forwarded.append(f"--model={model_string}")
                        if model == "optional":
                            print(f"hotdocs: using model {model_string} from hotdocs.toml "
                                  f"(pass --no-model to skip)", file=sys.stderr)

        base = _base_dir(repo_root, dir_, tool_root)
        config_file = os.path.join(repo_root, "hotdocs.toml")

        def dispatch():
            set_var = (os.path.isfile(config_file)
                       and not os.environ.get("VAR_HOTDOCS_CONFIG"))
            if set_var:
                os.environ["VAR_HOTDOCS_CONFIG"] = config_file
            try:
                return _invoke(row, base, tool_root, "main", lambda fn: fn(forwarded))
            finally:
                if set_var:
                    os.environ.pop("VAR_HOTDOCS_CONFIG", None)

    if not help_mode:
        return dispatch()

    buffer = io.StringIO()
    with contextlib.redirect_stderr(buffer):
        code = dispatch()
    captured = buffer.getvalue()
    if code == 2 and captured.startswith("usage error:"):
        output_fn(f"hotdocs {' '.join(words)}: {summary}")
        for line in captured.splitlines()[1:]:
            if line:
                output_fn(line)
        return 0
    sys.stderr.write(captured)
    return code


def main(argv: list[str] | None = None) -> int:
    return run(argv)
