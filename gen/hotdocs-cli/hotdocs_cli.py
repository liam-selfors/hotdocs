"""The single `hotdocs` command: routes `hotdocs <verb> ...` to its component."""

import contextlib
import hashlib
import importlib
import importlib.util
import io
import os
import sys
import tomllib
from pathlib import Path

# (verb words, dir, module, strip, model, summary)
VERB_TABLE = [
    ("lint", "gen/spec-linter", "spec_linter", 1, "no", "validate the spec corpus"),
    ("impact", "gen/impact-analyzer", "impact_analyzer", 1, "no", "blast radius of a change"),
    ("assemble", "gen/spec-bundle-assembler", "spec_bundle_assembler", 1, "no", "build a component's spec bundle"),
    ("compile-criteria", "pipeline/criterion-compiler", "criterion_compiler", 1, "no", "compile the compiled criteria"),
    ("author-test", "gen/test-author", "test_author", 1, "required", "write one criterion's test"),
    ("verify-component", "gen/verifier-orchestrator", "verifier_orchestrator", 1, "no", "verify one component"),
    ("generate", "gen/component-gate-runner", "component_gate_runner", 0, "required", "generate and verify a component"),
    ("verify", "gen/provenance-tracker", "provenance_tracker", 0, "optional", "is everything ready"),
    ("track feedback", "gen/provenance-tracker", "provenance_tracker", 0, "no", "last failing requirements"),
    ("track ui build", "gen/provenance-tracker-ui", "provenance_tracker_ui", 0, "optional", "build the readiness page"),
    ("provenance check", "gen/provenance-checker", "provenance_checker", 1, "no", "is provenance a hit"),
    ("provenance write", "gen/provenance-writer", "provenance_writer", 0, "no", "write a provenance manifest"),
    ("license-scan", "gen/license-scanner", "license_scanner", 1, "no", "license scan one component"),
    ("secret-scan", "gen/secret-scanner", "secret_scanner", 1, "no", "scan for secrets"),
    ("review-packet build", "gen/review-packet-builder", "review_packet_builder", 0, "no", "build a review packet"),
    ("decision-drift", "gen/decision-drift-detector", "decision_drift_detector", 0, "no", "decisions out of step with specs"),
    ("decision-impact", "gen/decision-drift-detector", "decision_drift_detector", 0, "no", "what a decision touches"),
    ("docs-site build", "gen/docs-site-renderer", "docs_site_renderer.cli", 2, "no", "render the docs site"),
    ("corpus-graph build", "gen/corpus-graph-builder", "corpus_graph_builder.cli", 1, "no", "build the corpus graph"),
    ("assist", "gen/spec-completeness-assistant", "spec_completeness_assistant", 1, "optional", "review a spec change"),
    ("spec check", "gen/spec-reviewer", "spec_reviewer", 2, "optional", "check criteria from their test authors' view"),
    ("decision new", "gen/spec-scaffolder", "spec_scaffolder", 0, "no", "draft the next decision record"),
    ("decision ratify", "gen/spec-scaffolder", "spec_scaffolder", 0, "no", "ratify a decision record"),
    ("decision record-commit", "gen/spec-scaffolder", "spec_scaffolder", 0, "no", "record the commit that landed a decision"),
    ("component new", "gen/spec-scaffolder", "spec_scaffolder", 0, "no", "lay out a new component"),
    ("kind new", "gen/spec-scaffolder", "spec_scaffolder", 0, "no", "scaffold a new asset kind"),
    ("capability new", "gen/spec-scaffolder", "spec_scaffolder", 0, "no", "lay out a new capability"),
    ("upstream sync", "gen/upstream-linker", "upstream_linker", 0, "no", "write upstream shims and build the environment"),
    ("init", "gen/hotdocs-init", "hotdocs_init", 1, "no", "set up a new project"),
]

USAGE = "usage: hotdocs <verb words> [args...] | hotdocs [--help | -h | help | --version]"

CONFIG_VAR = "VAR_HOTDOCS_CONFIG"


def _default_tool_root():
    here = Path(os.path.abspath(__file__))
    for parent in here.parents:
        if parent.name == "gen":
            return parent.parent


def _tool_version(tool_root):
    try:
        data = tomllib.loads((Path(tool_root) / "pyproject.toml").read_bytes().decode("utf-8"))
    except (OSError, ValueError):
        return "unknown"
    project = data.get("project")
    if isinstance(project, dict):
        version = project.get("version")
        if isinstance(version, str) and version:
            return version
    return "unknown"


def _verb_lines():
    width = max(len(row[0]) for row in VERB_TABLE)
    return [f"  {row[0]:<{width}}  {row[5]}" for row in VERB_TABLE]


def _match(argv):
    for row in sorted(VERB_TABLE, key=lambda r: -len(r[0].split())):
        words = row[0].split()
        if argv[: len(words)] == words:
            return row
    return None


def _get(obj, key):
    if obj is None:
        return None
    if isinstance(obj, dict):
        return obj.get(key)
    return getattr(obj, key, None)


def _locate(repo_root, tool_root, directory):
    candidate = Path(repo_root) / directory
    if candidate.is_dir():
        return candidate
    return Path(tool_root) / directory


def _module_file(base, module):
    rel = module.replace(".", "/")
    single = base / (rel + ".py")
    if single.is_file():
        return single
    package = base / rel / "__init__.py"
    if package.is_file():
        return package
    return None


def _drop(name):
    for key in list(sys.modules):
        if key == name or key.startswith(name + "."):
            del sys.modules[key]


@contextlib.contextmanager
def _loaded(base, module, path):
    if "." in module:
        package = module.split(".")[0]
        _drop(package)
        sys.path.insert(0, str(base))
        try:
            importlib.invalidate_caches()
            yield importlib.import_module(module)
        finally:
            _drop(package)
            sys.path.remove(str(base))
    else:
        digest = hashlib.sha256(str(base).encode("utf-8")).hexdigest()[:16]
        name = f"_hotdocs_cli_{module}_{digest}"
        _drop(name)
        spec = importlib.util.spec_from_file_location(name, path)
        loaded = importlib.util.module_from_spec(spec)
        sys.modules[name] = loaded
        try:
            spec.loader.exec_module(loaded)
            yield loaded
        finally:
            _drop(name)


@contextlib.contextmanager
def _config_env(repo_root):
    config = os.path.join(repo_root, "hotdocs.toml")
    set_it = CONFIG_VAR not in os.environ and os.path.isfile(config)
    if set_it:
        os.environ[CONFIG_VAR] = config
    try:
        yield
    finally:
        if set_it:
            os.environ.pop(CONFIG_VAR, None)


def _repo_root(rest, cwd):
    for i, tok in enumerate(rest):
        if tok.startswith("--repo-root="):
            return os.path.abspath(os.path.join(cwd, tok[len("--repo-root="):])), True
        if tok == "--repo-root" and i + 1 < len(rest):
            return os.path.abspath(os.path.join(cwd, rest[i + 1])), True
    return os.path.abspath(cwd), False


def _apply_model(forwarded, rest, model, repo_root, tool_root):
    if "--no-model" in rest:
        return [tok for tok in forwarded if tok != "--no-model"]
    if any(tok == "--model" or tok.startswith("--model=") for tok in rest):
        return forwarded
    base = _locate(repo_root, tool_root, "gen/llm-endpoint")
    path = _module_file(base, "llm_endpoint")
    with _loaded(base, "llm_endpoint", path) as endpoint:
        try:
            config = endpoint.load_config(Path(repo_root) / "hotdocs.toml")
        except ValueError as exc:
            print(str(exc), file=sys.stderr)
            return forwarded
    provider = _get(config, "provider")
    name = _get(config, "model")
    if provider and name:
        model_string = f"{provider}:{name}"
        forwarded.append(f"--model={model_string}")
        if model == "optional":
            print(
                f"hotdocs: using model {model_string} from hotdocs.toml (pass --no-model to skip)",
                file=sys.stderr,
            )
    return forwarded


def _invoke(fn, args, kwargs):
    try:
        result = fn(args, **kwargs)
    except SystemExit as exc:
        code = exc.code
        if code is None:
            return 0
        return code if isinstance(code, int) else 1
    except Exception as exc:
        if type(exc).__name__ != "ModelResolutionError":
            raise
        print("usage error: " + " ".join(str(exc).splitlines()), file=sys.stderr)
        return 2
    return 0 if result is None else result


def _call(row, base, tool_root, attr, prepare, kwargs, help_mode, output_fn):
    words, directory, module, _strip, _model, summary = row
    path = _module_file(base, module)
    if path is None:
        missing = Path(tool_root) / directory / (module.replace(".", "/") + ".py")
        print(f"hotdocs: {words}: component not found: {missing}", file=sys.stderr)
        return 2
    with _loaded(base, module, path) as component:
        fn = getattr(component, attr, None)
        if fn is None:
            print(
                f"hotdocs: {words}: {directory}/{module} is not available (it has no {attr})",
                file=sys.stderr,
            )
            return 2
        args = prepare()
        if not help_mode:
            return _invoke(fn, args, kwargs)
        captured = io.StringIO()
        with contextlib.redirect_stderr(captured):
            code = _invoke(fn, args, kwargs)
    text = captured.getvalue()
    if code == 2 and text.startswith("usage error:"):
        output_fn(f"hotdocs {words}: {summary}")
        for line in text.splitlines()[1:]:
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

    words, directory, _module, strip, model, _summary = row
    rest = argv[len(words.split()):]
    help_mode = "--help" in rest or "-h" in rest
    forwarded = argv[strip:]

    if words == "init":
        kwargs = {
            "tool_root": tool_root,
            "input_fn": input_fn,
            "output_fn": output_fn,
            "env": env,
            "cwd": cwd,
        }
        base = Path(tool_root) / directory
        return _call(row, base, tool_root, "run", lambda: forwarded, kwargs, help_mode, output_fn)

    repo_root, given = _repo_root(rest, cwd)
    if not given:
        forwarded.append(f"--repo-root={repo_root}")

    def prepare():
        if model != "no" and not help_mode:
            return _apply_model(forwarded, rest, model, repo_root, tool_root)
        return forwarded

    base = _locate(repo_root, tool_root, directory)
    with _config_env(repo_root):
        return _call(row, base, tool_root, "main", prepare, {}, help_mode, output_fn)


def main(argv=None):
    return run(argv)
