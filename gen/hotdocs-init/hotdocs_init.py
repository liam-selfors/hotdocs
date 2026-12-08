"""hotdocs init: set up a project for the tool.

Creates the project skeleton, reports missing prerequisites, and chooses and
tests a language-model provider through ``llm-endpoint``.
"""
from __future__ import annotations

import hashlib
import importlib.metadata
import importlib.util
import json
import os
import re
import shutil
import sys
from pathlib import Path

USAGE = (
    "usage: hotdocs init [<dir>] [--example] [--reconfigure] [--provider <name>] "
    "[--model <name>] [--base-url <url>] [--api-key-env <NAME>] "
    "[--auth <login|key>] [--no-test] [--yes]"
)

_VALUE_FLAGS = ("--provider", "--model", "--base-url", "--api-key-env", "--auth")
_BOOL_FLAGS = ("--example", "--reconfigure", "--no-test", "--yes")
_ENV_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")

_DIRS = ("specs/product", "specs/components", "specs/decisions", "gen", "verification")
_GITKEEP_DIRS = ("specs/product", "specs/components", "specs/decisions", "verification")
_GITIGNORE_LINES = ("/.hotdocs/", "__pycache__/", "*.pyc", ".venv/", "/dist/")
_GLOSSARY = (
    "# Glossary\n"
    "\n"
    "This file defines the terms this project's specs use, so that every spec "
    "uses each term in the same way.\n"
)
_ENDPOINT_MISSING = "provider not configured: gen/llm-endpoint is missing"


class _UsageError(Exception):
    pass


def _get(obj, key):
    if isinstance(obj, dict):
        return obj.get(key)
    return getattr(obj, key, None)


def _err(message):
    print(message, file=sys.stderr)


def _usage(cause):
    _err(f"usage error: {cause}")
    _err(USAGE)
    return 2


def _parse(argv):
    opts = {flag: None for flag in _VALUE_FLAGS}
    opts.update({flag: False for flag in _BOOL_FLAGS})
    positional = []
    i = 0
    while i < len(argv):
        tok = argv[i]
        if tok.startswith("-") and tok != "-":
            name, eq, value = tok.partition("=")
            if name in _VALUE_FLAGS:
                if not eq:
                    if i + 1 >= len(argv):
                        raise _UsageError(f"{name} needs a value")
                    i += 1
                    value = argv[i]
                opts[name] = value
            elif tok in _BOOL_FLAGS:
                opts[tok] = True
            else:
                raise _UsageError(f"unknown argument {tok}")
        else:
            if positional:
                raise _UsageError(f"unexpected second directory argument {tok}")
            positional.append(tok)
        i += 1

    if opts["--api-key-env"] is not None and not _ENV_NAME.fullmatch(opts["--api-key-env"]):
        raise _UsageError(
            "--api-key-env must be an environment variable name "
            "(letters, digits, _, not starting with a digit)"
        )
    if opts["--auth"] is not None and opts["--auth"] not in ("login", "key"):
        raise _UsageError("--auth must be login or key")
    provider = opts["--provider"]
    if provider == "claude-cli" and (
        opts["--base-url"] is not None or opts["--api-key-env"] is not None
    ):
        raise _UsageError("--base-url and --api-key-env do not apply to claude-cli")
    if opts["--auth"] is not None and provider is not None and provider != "claude-cli":
        raise _UsageError("--auth applies only to claude-cli")
    return opts, positional


def _check_provider_flags(opts, providers):
    provider = opts["--provider"]
    if provider not in providers:
        raise _UsageError("--provider must be one of: " + ", ".join(providers))
    spec = providers[provider]
    if not _get(spec, "suggested_model") and opts["--model"] is None:
        raise _UsageError(f"--provider {provider} needs --model")
    if _get(spec, "needs_base_url") and opts["--base-url"] is None:
        raise _UsageError(f"--provider {provider} needs --base-url")


def _refusals(target, root):
    if target.resolve() == root.resolve():
        return [f"refusing: {target} is the tool's own repository"]
    gen = target / "gen"
    if not gen.is_dir():
        return []
    return [
        f"refusing: gen/{p.name} would shadow the tool's own component of that name"
        for p in sorted(gen.iterdir())
        if p.is_dir() and (root / "gen" / p.name).is_dir()
    ]


def _load_endpoint(root):
    base = root / "gen" / "llm-endpoint"
    path = base / "llm_endpoint.py"
    search = None
    if not path.is_file():
        path = base / "llm_endpoint" / "__init__.py"
        search = [str(path.parent)]
        if not path.is_file():
            return None
    digest = hashlib.sha256(str(path.resolve()).encode("utf-8")).hexdigest()[:16]
    name = f"_hotdocs_init_llm_endpoint_{digest}"
    spec = importlib.util.spec_from_file_location(name, path, submodule_search_locations=search)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _tool_version(root):
    try:
        import tomllib

        data = tomllib.loads((root / "pyproject.toml").read_bytes().decode("utf-8"))
        version = data["project"]["version"]
    except Exception:
        return "unknown"
    return version if isinstance(version, str) and version else "unknown"


def _report(output_fn, rel, existed):
    output_fn(f"{rel}: skipped (exists)" if existed else f"{rel}: created")


def _write_new(target, rel, data, output_fn):
    path = target / rel
    existed = path.exists()
    if not existed:
        path.write_bytes(data)
    _report(output_fn, rel, existed)


def _skeleton(target, root, output_fn):
    target.mkdir(parents=True, exist_ok=True)
    for rel in _DIRS:
        path = target / rel
        existed = path.exists()
        path.mkdir(parents=True, exist_ok=True)
        _report(output_fn, rel, existed)
        if rel in _GITKEEP_DIRS:
            _write_new(target, f"{rel}/.gitkeep", b"", output_fn)
    _write_new(target, "specs/glossary.md", _GLOSSARY.encode("utf-8"), output_fn)
    allowlist = json.dumps({"version": 1, "entries": []}, indent=2) + "\n"
    _write_new(target, ".secret-allowlist.json", allowlist.encode("utf-8"), output_fn)

    gitignore = target / ".gitignore"
    existed = gitignore.exists()
    text = gitignore.read_text(encoding="utf-8") if existed else ""
    present = set(text.splitlines())
    add = [line for line in _GITIGNORE_LINES if line not in present]
    if add:
        prefix = "\n" if text and not text.endswith("\n") else ""
        with gitignore.open("a", encoding="utf-8") as fh:
            fh.write(prefix + "\n".join(add) + "\n")
    _report(output_fn, ".gitignore", existed)

    marker = target / ".hotdocs-tool.json"
    if marker.exists():
        _report(output_fn, ".hotdocs-tool.json", True)
    else:
        content = json.dumps({"tool_version": _tool_version(root)}) + "\n"
        _write_new(target, ".hotdocs-tool.json", content.encode("utf-8"), output_fn)


def _copy_example(target, root, output_fn):
    src = root / "examples" / "slugify"
    for file in sorted(p for p in src.rglob("*") if p.is_file()):
        rel = file.relative_to(src)
        dest = target / rel
        existed = dest.exists()
        if not existed:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(file.read_bytes())
        _report(output_fn, rel.as_posix(), existed)


def _detect(ep, env, env_given):
    if env_given:
        return ep.detect_providers(env=env)
    return ep.detect_providers()


def _ask(input_fn, label, default, required):
    prompt = f"{label} [{default}]:" if default else f"{label}:"
    while True:
        value = input_fn(prompt + " ").strip() or default
        if value or not required:
            return value


def _ask_provider(entries, input_fn, output_fn):
    names = [_get(e, "provider") for e in entries]
    output_fn("Providers:")
    for number, (name, entry) in enumerate(zip(names, entries), 1):
        if _get(entry, "available"):
            status = "available"
        else:
            status = f"not available: {_get(entry, 'reason')}"
        output_fn(f"  {number}. {name} ({status})")
    available = [n for n, e in zip(names, entries) if _get(e, "available")]
    default = available[0] if available else names[0]
    while True:
        answer = input_fn(f"Provider [{default}]: ").strip()
        if not answer:
            return default
        if answer in names:
            return answer
        if answer.isdecimal() and 1 <= int(answer) <= len(names):
            return names[int(answer) - 1]


def _configure(ep, opts, cfg_path, input_fn, output_fn, env, env_given):
    """Run the provider step. Returns (chosen provider or None, save did not fail)."""
    providers = ep.PROVIDERS
    interactive = opts["--provider"] is None and not opts["--yes"]
    if opts["--provider"] is not None:
        provider = opts["--provider"]
    elif opts["--yes"]:
        available = [e for e in _detect(ep, env, env_given) if _get(e, "available")]
        if not available:
            output_fn("no provider is available: nothing saved")
            return None, True
        provider = _get(available[0], "provider")
    else:
        provider = _ask_provider(_detect(ep, env, env_given), input_fn, output_fn)

    spec = providers[provider]
    needs_base_url = bool(_get(spec, "needs_base_url"))
    model = opts["--model"] or _get(spec, "suggested_model") or ""
    base_url = (opts["--base-url"] or _get(spec, "default_base_url") or "") if needs_base_url else ""
    api_key_env = opts["--api-key-env"] or _get(spec, "default_api_key_env") or ""
    if interactive:
        model = _ask(input_fn, "Model", model, True)
        if needs_base_url:
            base_url = _ask(input_fn, "Base URL", base_url, True)
        if provider != "claude-cli":
            api_key_env = _ask(input_fn, "API key environment variable name", api_key_env, False)

    kwargs = {}
    if base_url:
        kwargs["base_url"] = base_url
    if api_key_env:
        kwargs["api_key_env"] = api_key_env
    if opts["--auth"]:
        kwargs["auth"] = opts["--auth"]

    failed = False
    if not opts["--no-test"]:
        try:
            result = ep.check_connection(provider, model, **kwargs)
        except ValueError as exc:
            output_fn(f"connection failed: invalid: {exc}")
            failed = True
        else:
            if _get(result, "ok"):
                output_fn("connection ok")
            else:
                error = _get(result, "error")
                output_fn(
                    f"connection failed: {_get(error, 'category')}: {_get(error, 'message')}"
                )
                failed = True
    if failed:
        if interactive:
            if input_fn("Save anyway? [y/N] ").strip().lower() not in ("y", "yes"):
                output_fn("hotdocs.toml: not saved")
                return provider, True
        else:
            output_fn("warning: the connection test failed; saving the configuration anyway")

    try:
        ep.save_config(cfg_path, provider, model, **kwargs)
    except ValueError as exc:
        _err(f"could not save: {exc}")
        return provider, False
    output_fn("hotdocs.toml: saved")
    return provider, True


def _configured_provider(ep, cfg_path):
    if ep is None:
        return None
    try:
        config = ep.load_config(cfg_path)
    except ValueError:
        return None
    return _get(config, "provider") if config else None


def _prerequisites(root, tool_root_str, provider, env):
    missing = []
    if sys.version_info < (3, 11):
        missing.append(("Python 3.11 or newer", "install Python 3.11 or newer"))
    requirements = root / "requirements.txt"
    if requirements.is_file():
        for raw in requirements.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if line.startswith("#") or "==" not in line:
                continue
            try:
                importlib.metadata.version(line.split("==", 1)[0].strip())
            except importlib.metadata.PackageNotFoundError:
                missing.append((line, f"pip install -r {tool_root_str}/requirements.txt"))
    if provider == "claude-cli" and shutil.which("claude", path=env.get("PATH")) is None:
        missing.append(("claude on PATH", "install Claude Code and sign in"))
    return missing


def run(argv, *, tool_root, input_fn=None, output_fn=None, env=None, cwd=None) -> int:
    input_fn = input if input_fn is None else input_fn
    output_fn = print if output_fn is None else output_fn
    env_given = env is not None
    env = os.environ if env is None else env
    cwd = Path(os.getcwd() if cwd is None else cwd)
    tool_root_str = os.fspath(tool_root)
    root = Path(tool_root)

    try:
        opts, positional = _parse(list(argv))
    except _UsageError as exc:
        return _usage(exc)
    target = cwd / positional[0] if positional else cwd

    refusals = _refusals(target, root)
    if refusals:
        for line in refusals:
            _err(line)
        return 1

    ep = _load_endpoint(root)
    if ep is not None and opts["--provider"] is not None:
        try:
            _check_provider_flags(opts, ep.PROVIDERS)
        except _UsageError as exc:
            return _usage(exc)

    cfg_path = target / "hotdocs.toml"

    if opts["--reconfigure"]:
        if not (target / ".hotdocs-tool.json").is_file():
            _err(f"{target} is not an initialised hotdocs project: run hotdocs init first")
            return 1
        if ep is None:
            _err(_ENDPOINT_MISSING)
            return 1
        _, saved_ok = _configure(ep, opts, cfg_path, input_fn, output_fn, env, env_given)
        return 0 if saved_ok else 1

    _skeleton(target, root, output_fn)
    if opts["--example"]:
        _copy_example(target, root, output_fn)

    if cfg_path.exists():
        output_fn("hotdocs.toml: skipped (exists)")
        provider = _configured_provider(ep, cfg_path)
    elif ep is None:
        output_fn(_ENDPOINT_MISSING)
        provider = None
    else:
        provider, _ = _configure(ep, opts, cfg_path, input_fn, output_fn, env, env_given)

    missing = _prerequisites(root, tool_root_str, provider, env)
    for what, fix in missing:
        output_fn(f"missing: {what}")
        output_fn(f"  fix: {fix}")

    output_fn("next steps:")
    output_fn("  hotdocs lint")
    if opts["--example"]:
        output_fn("  hotdocs generate comp-slugify")
    output_fn("  hotdocs verify")
    output_fn(f"  guide: {tool_root_str}/QUICKSTART.md")
    return 3 if missing else 0


def main(argv: list[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    tool_root = next(p.parent for p in Path(__file__).resolve().parents if p.name == "gen")
    return run(argv, tool_root=tool_root)
