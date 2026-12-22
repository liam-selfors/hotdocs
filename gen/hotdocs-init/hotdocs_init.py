"""hotdocs init: set up a project for the tool.

Creates the project skeleton, reports missing prerequisites, and chooses
and tests a language-model provider through llm-endpoint.
"""
from __future__ import annotations

import importlib.metadata
import importlib.util
import json
import os
import re
import shutil
import sys
import tomllib
from pathlib import Path

USAGE = (
    "usage: hotdocs init [<dir>] [--example] [--reconfigure] [--provider <name>] "
    "[--model <name>] [--base-url <url>] [--api-key-env <NAME>] "
    "[--auth <login|key>] [--no-test] [--yes] | "
    "hotdocs init [<dir>] --check [--model <name>]"
)

VALUE_FLAGS = ("--provider", "--model", "--base-url", "--api-key-env", "--auth")
BOOL_FLAGS = ("--example", "--reconfigure", "--no-test", "--yes", "--check")

SKELETON_DIRS = (
    "specs/product",
    "specs/components",
    "specs/decisions",
    "gen",
    "verification",
)
GITKEEP_DIRS = ("specs/product", "specs/components", "specs/decisions", "verification")
GITIGNORE_LINES = ("/.hotdocs/", "__pycache__/", "*.pyc", ".venv/", "/dist/")
GLOSSARY_TEXT = "# Glossary\n\nThis file defines, once each, the terms this project's specs use.\n"
ENV_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
ENDPOINT_MISSING = "provider not configured: gen/llm-endpoint is missing"


class _UsageError(Exception):
    pass


def _get(obj, key):
    """Dual dict-or-attribute access."""
    if isinstance(obj, dict):
        return obj.get(key)
    return getattr(obj, key, None)


def _err(message):
    print(message, file=sys.stderr)


def _usage(cause):
    _err(f"usage error: {cause}")
    _err(USAGE)
    return 2


# ---------------------------------------------------------------- arguments


def _parse(argv):
    opts = {}
    positionals = []
    i = 0
    while i < len(argv):
        tok = argv[i]
        if tok.startswith("-"):
            name, eq, value = tok.partition("=")
            if name in VALUE_FLAGS:
                if not eq:
                    if i + 1 >= len(argv):
                        raise _UsageError(f"{name} needs a value")
                    i += 1
                    value = argv[i]
                opts[name] = value
            elif tok in BOOL_FLAGS:
                opts[tok] = True
            else:
                raise _UsageError(f"unknown argument: {name}")
        else:
            if positionals:
                raise _UsageError(f"unexpected argument: {tok}")
            positionals.append(tok)
        i += 1
    return opts, positionals


def _static_checks(opts):
    if "--check" in opts and set(opts) - {"--check", "--model"}:
        raise _UsageError("--check takes no flag but --model")
    if "--api-key-env" in opts and not ENV_NAME.fullmatch(opts["--api-key-env"]):
        raise _UsageError(
            "--api-key-env must name an environment variable "
            "(letters, digits, _, not starting with a digit)"
        )
    if "--auth" in opts and opts["--auth"] not in ("login", "key"):
        raise _UsageError("--auth must be login or key")
    provider = opts.get("--provider")
    if provider == "claude-cli" and ("--base-url" in opts or "--api-key-env" in opts):
        raise _UsageError("--base-url and --api-key-env do not apply to claude-cli")
    if "--auth" in opts and provider is not None and provider != "claude-cli":
        raise _UsageError("--auth applies only to claude-cli")


def _provider_usage(opts, providers):
    provider = opts["--provider"]
    if provider not in providers:
        return "unknown --provider; choose one of: " + ", ".join(list(providers))
    info = providers[provider]
    if not _get(info, "suggested_model") and "--model" not in opts:
        return f"--provider {provider} needs --model"
    if _get(info, "needs_base_url") and "--base-url" not in opts:
        return f"--provider {provider} needs --base-url"
    return None


# ---------------------------------------------------------------- tool root


def _tool_version(tool_root):
    try:
        data = tomllib.loads((Path(tool_root) / "pyproject.toml").read_bytes().decode("utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        return "unknown"
    project = data.get("project")
    version = project.get("version") if isinstance(project, dict) else None
    if isinstance(version, str) and version:
        return version
    return "unknown"


def _load_endpoint(tool_root):
    base = Path(tool_root) / "gen" / "llm-endpoint"
    path = base / "llm_endpoint.py"
    search = None
    if not path.is_file():
        path = base / "llm_endpoint" / "__init__.py"
        if not path.is_file():
            return None
        search = [str(path.parent)]
    spec = importlib.util.spec_from_file_location(
        "llm_endpoint", str(path), submodule_search_locations=search
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules["llm_endpoint"] = module
    spec.loader.exec_module(module)
    return module


def _refusals(project, tool_root):
    root = Path(tool_root)
    if project.resolve() == root.resolve():
        return [f"refused: {project} is the tool's own repository"]
    lines = []
    project_gen = project / "gen"
    if project_gen.is_dir():
        for child in sorted(project_gen.iterdir(), key=lambda p: p.name):
            if child.is_dir() and (root / "gen" / child.name).is_dir():
                lines.append(
                    f"refused: gen/{child.name} would shadow the tool's own component"
                )
    return lines


# ---------------------------------------------------------------- skeleton


def _write_new(project, rel, data, output_fn):
    path = project / rel
    if path.exists():
        output_fn(f"{rel}: skipped (exists)")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    output_fn(f"{rel}: created")


def _skeleton(project, output_fn):
    for rel in SKELETON_DIRS:
        path = project / rel
        if path.exists():
            output_fn(f"{rel}: skipped (exists)")
        else:
            path.mkdir(parents=True)
            output_fn(f"{rel}: created")
    for rel in GITKEEP_DIRS:
        _write_new(project, f"{rel}/.gitkeep", b"", output_fn)
    _write_new(project, "specs/glossary.md", GLOSSARY_TEXT.encode("utf-8"), output_fn)
    allowlist = json.dumps({"version": 1, "entries": []}, indent=2) + "\n"
    _write_new(project, ".secret-allowlist.json", allowlist.encode("utf-8"), output_fn)

    gitignore = project / ".gitignore"
    if gitignore.exists():
        existing = gitignore.read_bytes().decode("utf-8")
        output_fn(".gitignore: skipped (exists)")
    else:
        existing = ""
        output_fn(".gitignore: created")
    present = existing.splitlines()
    add = [line for line in GITIGNORE_LINES if line not in present]
    prefix = "\n" if existing and not existing.endswith("\n") else ""
    with gitignore.open("ab") as fh:
        fh.write((prefix + "".join(line + "\n" for line in add)).encode("utf-8"))


def _write_marker(project, tool_root):
    marker = project / ".hotdocs-tool.json"
    if not marker.exists():
        text = json.dumps({"tool_version": _tool_version(tool_root)}, indent=2) + "\n"
        marker.write_bytes(text.encode("utf-8"))


def _copy_example(project, tool_root, output_fn):
    source = Path(tool_root) / "examples" / "slugify"
    for src in sorted(source.rglob("*")):
        if not src.is_file():
            continue
        rel = src.relative_to(source).as_posix()
        dst = project / rel
        if dst.exists():
            output_fn(f"kept existing {rel}")
        else:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dst)
            output_fn(f"copied example file {rel}")


# ---------------------------------------------------------------- prerequisites


def _requirement_lines(tool_root):
    path = Path(tool_root) / "requirements.txt"
    if not path.is_file():
        return []
    lines = []
    for raw in path.read_bytes().decode("utf-8").splitlines():
        line = raw.strip()
        if "==" in line and not line.startswith("#"):
            lines.append(line)
    return lines


def _prerequisites(tool_root, provider, env, output_fn):
    missing = []
    if sys.version_info < (3, 11):
        missing.append(("Python 3.11 or newer", "install Python 3.11 or newer"))
    for line in _requirement_lines(tool_root):
        name = line.split("==", 1)[0].strip()
        try:
            importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            missing.append((line, f"pip install -r {tool_root}/requirements.txt"))
    if provider == "claude-cli" and shutil.which("claude", path=env.get("PATH")) is None:
        missing.append(("claude on PATH", "install Claude Code and sign in"))
    for what, fix in missing:
        output_fn(f"missing: {what}")
        output_fn(f"  fix: {fix}")
    return bool(missing)


# ---------------------------------------------------------------- provider step


def _connect(endpoint, provider, model, kwargs, output_fn):
    try:
        result = endpoint.check_connection(provider, model, **kwargs)
    except ValueError as exc:
        output_fn(f"connection failed: invalid: {exc}")
        return False
    if _get(result, "ok"):
        output_fn("connection ok")
        return True
    error = _get(result, "error")
    output_fn(f"connection failed: {_get(error, 'category')}: {_get(error, 'message')}")
    return False


def _detect(endpoint, env, env_given):
    if env_given:
        return endpoint.detect_providers(env=env)
    return endpoint.detect_providers()


def _ask(input_fn, label, default):
    text = f"{label} [{default}]:" if default else f"{label}:"
    return input_fn(text + " ").strip() or default


def _ask_required(input_fn, label, default):
    while True:
        answer = _ask(input_fn, label, default)
        if answer:
            return answer


def _ask_provider(detected, input_fn, output_fn):
    names = [_get(entry, "provider") for entry in detected]
    output_fn("Providers:")
    for index, entry in enumerate(detected, start=1):
        if _get(entry, "available"):
            state = "available"
        else:
            state = f"not available: {_get(entry, 'reason')}"
        output_fn(f"  {index}. {names[index - 1]} ({state})")
    available = [names[i] for i, entry in enumerate(detected) if _get(entry, "available")]
    default = available[0] if available else names[0]
    while True:
        answer = input_fn(f"Provider [{default}]: ").strip()
        if not answer:
            return default
        if answer in names:
            return answer
        if answer.isdigit() and 1 <= int(answer) <= len(names):
            return names[int(answer) - 1]


def _provider_step(endpoint, opts, project, input_fn, output_fn, env, env_given):
    """Configure the provider. Returns (provider chosen or None, save did not fail)."""
    providers = _get(endpoint, "PROVIDERS")
    interactive = "--provider" not in opts and "--yes" not in opts
    if "--provider" in opts:
        provider = opts["--provider"]
    elif interactive:
        provider = _ask_provider(_detect(endpoint, env, env_given), input_fn, output_fn)
    else:
        detected = _detect(endpoint, env, env_given)
        available = [_get(e, "provider") for e in detected if _get(e, "available")]
        if not available:
            output_fn("no provider is available: nothing saved")
            return None, True
        provider = available[0]

    info = providers[provider]
    suggested = _get(info, "suggested_model") or ""
    default_base_url = _get(info, "default_base_url") or ""
    default_key_env = _get(info, "default_api_key_env") or ""
    needs_base_url = bool(_get(info, "needs_base_url"))

    base_url = None
    api_key_env = None
    if interactive:
        model = _ask_required(input_fn, "Model", suggested)
        if needs_base_url:
            base_url = _ask_required(input_fn, "Base URL", default_base_url)
        if provider != "claude-cli":
            api_key_env = _ask(
                input_fn, "API key environment variable NAME", default_key_env
            ) or None
    else:
        model = opts.get("--model") or suggested
        if needs_base_url:
            base_url = opts.get("--base-url") or default_base_url
        if provider != "claude-cli":
            api_key_env = opts.get("--api-key-env") or default_key_env or None

    kwargs = {}
    if base_url:
        kwargs["base_url"] = base_url
    if api_key_env:
        kwargs["api_key_env"] = api_key_env
    if "--auth" in opts:
        kwargs["auth"] = opts["--auth"]

    if "--no-test" not in opts:
        if not _connect(endpoint, provider, model, kwargs, output_fn):
            if interactive:
                answer = input_fn("Save anyway? [y/N] ").strip().lower()
                if answer not in ("y", "yes"):
                    output_fn("nothing saved")
                    return provider, True
            else:
                _err("warning: the connection failed; saving the configuration anyway")

    try:
        endpoint.save_config(project / "hotdocs.toml", provider, model, **kwargs)
    except ValueError as exc:
        _err(f"could not save: {exc}")
        return provider, False
    output_fn("saved hotdocs.toml")
    return provider, True


# ---------------------------------------------------------------- modes


def _check(project, shown_dir, tool_root, opts, env, output_fn):
    if not (project / ".hotdocs-tool.json").exists():
        _err(f"not an initialised project: {shown_dir}")
        return 1
    endpoint = _load_endpoint(tool_root)
    cfg = None
    lines = []
    test = False
    if endpoint is None:
        lines = [ENDPOINT_MISSING]
    else:
        try:
            cfg = endpoint.load_config(project / "hotdocs.toml")
        except ValueError as exc:
            lines = [f"connection failed: invalid: {exc}"]
        else:
            if cfg is None:
                lines = ["missing: a model provider", "  fix: hotdocs init --reconfigure"]
            elif "--model" not in opts and _get(cfg, "model") is None:
                lines = [
                    "missing: a model",
                    "  fix: hotdocs init --check --model <name>, "
                    "or set model in the [llm] table of hotdocs.toml",
                ]
            else:
                test = True

    missing = _prerequisites(tool_root, _get(cfg, "provider"), env, output_fn)
    for line in lines:
        output_fn(line)
    connection_ok = False
    if test:
        model = opts["--model"] if "--model" in opts else _get(cfg, "model")
        kwargs = {}
        for key in ("base_url", "api_key_env", "auth"):
            value = _get(cfg, key)
            if value:
                kwargs[key] = value
        connection_ok = _connect(endpoint, _get(cfg, "provider"), model, kwargs, output_fn)
    return 0 if connection_ok and not missing else 3


def run(argv, *, tool_root, input_fn=None, output_fn=None, env=None, cwd=None) -> int:
    env_given = env is not None
    input_fn = input if input_fn is None else input_fn
    output_fn = print if output_fn is None else output_fn
    env = os.environ if env is None else env

    try:
        opts, positionals = _parse(list(argv))
        _static_checks(opts)
    except _UsageError as exc:
        return _usage(exc)

    base = Path(cwd) if cwd is not None else Path.cwd()
    if positionals:
        project = base / positionals[0]
        shown_dir = positionals[0]
    else:
        project = base
        shown_dir = str(base)

    if "--check" in opts:
        return _check(project, shown_dir, tool_root, opts, env, output_fn)

    refusals = _refusals(project, tool_root)
    if refusals:
        for line in refusals:
            _err(line)
        return 1

    endpoint = _load_endpoint(tool_root)
    if "--provider" in opts and endpoint is not None:
        cause = _provider_usage(opts, _get(endpoint, "PROVIDERS"))
        if cause is not None:
            return _usage(cause)

    if "--reconfigure" in opts:
        if not (project / ".hotdocs-tool.json").exists():
            _err(f"not an initialised project: {shown_dir}")
            return 1
        if endpoint is None:
            _err(ENDPOINT_MISSING)
            return 1
        _, saved_ok = _provider_step(
            endpoint, opts, project, input_fn, output_fn, env, env_given
        )
        return 0 if saved_ok else 1

    project.mkdir(parents=True, exist_ok=True)
    _skeleton(project, output_fn)
    _write_marker(project, tool_root)
    if "--example" in opts:
        _copy_example(project, tool_root, output_fn)

    toml_path = project / "hotdocs.toml"
    provider = None
    if toml_path.exists():
        output_fn("hotdocs.toml: kept")
        if endpoint is not None:
            try:
                provider = _get(endpoint.load_config(toml_path), "provider")
            except ValueError:
                provider = None
    elif endpoint is None:
        output_fn(ENDPOINT_MISSING)
    else:
        provider, _ = _provider_step(
            endpoint, opts, project, input_fn, output_fn, env, env_given
        )

    missing = _prerequisites(tool_root, provider, env, output_fn)

    output_fn("next steps:")
    output_fn("  hotdocs lint")
    if "--example" in opts:
        output_fn("  hotdocs generate comp-slugify")
    output_fn("  hotdocs verify")
    output_fn(f"  guide: {tool_root}/QUICKSTART.md")
    return 3 if missing else 0


def _tool_root():
    here = Path(__file__).resolve()
    for parent in here.parents:
        if parent.name == "gen":
            return parent.parent
    return here.parent


def main(argv: list[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    return run(argv, tool_root=_tool_root())
