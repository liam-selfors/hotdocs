"""hotdocs init: set up a project for the tool, report what the machine
still needs, and choose and test a language-model provider."""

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
    "[--auth <login|key>] [--no-test] [--yes]\n"
    "       hotdocs init [<dir>] --check"
)

VALUE_FLAGS = ("--provider", "--model", "--base-url", "--api-key-env", "--auth")
BOOL_FLAGS = ("--example", "--reconfigure", "--no-test", "--yes", "--check")
AUTH_VALUES = ("login", "key")
ENV_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")

MARKER = ".hotdocs-tool.json"
CONFIG = "hotdocs.toml"
NOT_CONFIGURED = "provider not configured: gen/llm-endpoint is missing"
ENDPOINT_MODULE = "llm_endpoint"

GLOSSARY = (
    "# Glossary\n"
    "\n"
    "This file defines, once, each term this project's specs use, so every "
    "spec means the same thing by it.\n"
)
ALLOWLIST = (json.dumps({"version": 1, "entries": []}, indent=2) + "\n").encode("utf-8")
GITIGNORE_LINES = ("/.hotdocs/", "__pycache__/", "*.pyc", ".venv/", "/dist/")

SKELETON = (
    ("specs/product", None),
    ("specs/product/.gitkeep", b""),
    ("specs/components", None),
    ("specs/components/.gitkeep", b""),
    ("specs/decisions", None),
    ("specs/decisions/.gitkeep", b""),
    ("gen", None),
    ("verification", None),
    ("verification/.gitkeep", b""),
    ("specs/glossary.md", GLOSSARY.encode("utf-8")),
    (".secret-allowlist.json", ALLOWLIST),
)


class _UsageError(Exception):
    pass


def _get(obj, key):
    """Read `key` from a dependency value that may be a dict or an object."""
    if isinstance(obj, dict):
        return obj.get(key)
    return getattr(obj, key, None)


def _present(**values):
    """Keep only the keywords that have a value."""
    return {key: value for key, value in values.items() if value}


def _err(line):
    print(line, file=sys.stderr)


def _usage(cause):
    _err(f"usage error: {cause}")
    _err(USAGE)
    return 2


def _parse(argv):
    opts = {}
    flags = set()
    positional = []
    i = 0
    while i < len(argv):
        token = argv[i]
        i += 1
        if token in BOOL_FLAGS:
            flags.add(token)
            continue
        name, eq, value = token.partition("=")
        if name in VALUE_FLAGS:
            if not eq:
                if i >= len(argv):
                    raise _UsageError(f"{name} needs a value")
                value = argv[i]
                i += 1
            opts[name] = value
            continue
        if token.startswith("-"):
            raise _UsageError(f"unknown argument: {token}")
        if positional:
            raise _UsageError("only one <dir> argument is allowed")
        positional.append(token)

    if "--check" in flags and (len(flags) > 1 or opts):
        raise _UsageError("--check takes no other flag")
    auth = opts.get("--auth")
    if auth is not None and auth not in AUTH_VALUES:
        raise _UsageError("--auth must be login or key")
    if "--api-key-env" in opts and not ENV_NAME.fullmatch(opts["--api-key-env"]):
        raise _UsageError(
            "--api-key-env must name an environment variable "
            "(letters, digits, _, not starting with a digit)"
        )
    provider = opts.get("--provider")
    if provider == "claude-cli" and ("--base-url" in opts or "--api-key-env" in opts):
        raise _UsageError("--base-url and --api-key-env do not apply to claude-cli")
    if auth is not None and provider is not None and provider != "claude-cli":
        raise _UsageError("--auth applies only to claude-cli")
    return opts, flags, (positional[0] if positional else ".")


def _check_provider_flags(providers, opts):
    provider = opts["--provider"]
    if provider not in providers:
        raise _UsageError(
            f"unknown provider {provider}; choose one of: {', '.join(providers)}"
        )
    info = providers[provider]
    if not _get(info, "suggested_model") and "--model" not in opts:
        raise _UsageError(f"--provider {provider} needs --model")
    if _get(info, "needs_base_url") and "--base-url" not in opts:
        raise _UsageError(f"--provider {provider} needs --base-url")


def _load_endpoint(root):
    base = root / "gen" / "llm-endpoint"
    for path in (base / "llm_endpoint.py", base / "llm_endpoint" / "__init__.py"):
        if path.is_file():
            saved = sys.dont_write_bytecode
            sys.dont_write_bytecode = True
            try:
                spec = importlib.util.spec_from_file_location(
                    ENDPOINT_MODULE, path, submodule_search_locations=[str(path.parent)]
                )
                module = importlib.util.module_from_spec(spec)
                sys.modules[ENDPOINT_MODULE] = module
                spec.loader.exec_module(module)
            finally:
                sys.dont_write_bytecode = saved
            return module
    return None


def _tool_version(root):
    try:
        data = tomllib.loads((root / "pyproject.toml").read_bytes().decode("utf-8"))
    except (OSError, ValueError):
        return "unknown"
    project = data.get("project")
    version = project.get("version") if isinstance(project, dict) else None
    return version if isinstance(version, str) and version else "unknown"


def _ask(input_fn, label, default, required):
    text = f"{label} [{default}]: " if default else f"{label}: "
    while True:
        answer = input_fn(text).strip()
        if answer or default or not required:
            return answer or default


class _Init:
    def __init__(self, project, tool_root, opts, flags, input_fn, out, env, env_given):
        self.project = project
        self.tool_root = tool_root
        self.root = Path(tool_root)
        self.opts = opts
        self.flags = flags
        self.input_fn = input_fn
        self.out = out
        self.env = env
        self.env_given = env_given
        self.ep = None

    # -- refusal (R-INIT-002) -------------------------------------------------

    def refusal(self):
        if self.project.resolve() == self.root.resolve():
            return [f"refusing to init: {self.project} is the tool's own repository"]
        gen = self.project / "gen"
        clashes = []
        if gen.is_dir():
            for child in sorted(gen.iterdir()):
                if child.is_dir() and (self.root / "gen" / child.name).is_dir():
                    clashes.append(f"  gen/{child.name}")
        if clashes:
            return ["refusing to init: project components would shadow the tool's:"] + clashes
        return []

    # -- setup (R-INIT-001, R-INIT-002, R-INIT-006, R-INIT-008) ---------------

    def skeleton(self):
        self.project.mkdir(parents=True, exist_ok=True)
        for rel, content in SKELETON:
            path = self.project / rel
            if path.exists():
                self.out(f"{rel}: skipped (exists)")
                continue
            if content is None:
                path.mkdir(parents=True)
            else:
                path.write_bytes(content)
            self.out(f"{rel}: created")

        gitignore = self.project / ".gitignore"
        existed = gitignore.exists()
        text = gitignore.read_text(encoding="utf-8") if existed else ""
        lines = text.splitlines()
        add = [line for line in GITIGNORE_LINES if line not in lines]
        if add:
            prefix = "\n" if text and not text.endswith("\n") else ""
            with gitignore.open("a", encoding="utf-8") as handle:
                handle.write(prefix + "\n".join(add) + "\n")
        self.out(f".gitignore: {'skipped (exists)' if existed else 'created'}")

        marker = self.project / MARKER
        if not marker.exists():
            marker.write_text(
                json.dumps({"tool_version": _tool_version(self.root)}) + "\n",
                encoding="utf-8",
            )

    def copy_example(self):
        source = self.root / "examples" / "slugify"
        for path in sorted(source.rglob("*")):
            if path.is_file():
                dest = self.project / path.relative_to(source)
                if not dest.exists():
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(path, dest)

    # -- provider (R-INIT-004, R-INIT-005) ------------------------------------

    def ask_provider(self, entries):
        names = [_get(entry, "provider") for entry in entries]
        self.out("providers:")
        for number, entry in enumerate(entries, 1):
            status = "available" if _get(entry, "available") else "not available"
            self.out(f"  {number}. {names[number - 1]} ({status}) {_get(entry, 'reason') or ''}".rstrip())
        default = next((e for e in entries if _get(e, "available")), entries[0])
        while True:
            answer = self.input_fn(f"Provider [{_get(default, 'provider')}]: ").strip()
            if not answer:
                return default
            if answer.isdigit() and 1 <= int(answer) <= len(entries):
                return entries[int(answer) - 1]
            if answer in names:
                return entries[names.index(answer)]

    def connection(self, provider, model, keywords):
        try:
            result = self.ep.check_connection(provider, model, **keywords)
        except ValueError as error:
            self.out(f"connection failed: invalid: {error}")
            return False
        if _get(result, "ok"):
            self.out("connection ok")
            return True
        error = _get(result, "error")
        self.out(f"connection failed: {_get(error, 'category')}: {_get(error, 'message')}")
        return False

    def provider_step(self):
        """Return (the provider chosen, whether saving failed)."""
        providers = self.ep.PROVIDERS
        asked = "--provider" not in self.opts and "--yes" not in self.flags
        if "--provider" in self.opts:
            provider = self.opts["--provider"]
            model = _get(providers[provider], "suggested_model")
        else:
            entries = (
                self.ep.detect_providers(env=self.env)
                if self.env_given
                else self.ep.detect_providers()
            )
            available = [entry for entry in entries if _get(entry, "available")]
            if asked:
                entry = self.ask_provider(entries)
            elif available:
                entry = available[0]
            else:
                self.out("no model provider is available: nothing saved")
                return None, False
            provider = _get(entry, "provider")
            model = _get(entry, "suggested_model")

        info = providers[provider]
        needs_url = _get(info, "needs_base_url")
        model = self.opts.get("--model") or model
        base_url = (self.opts.get("--base-url") or _get(info, "default_base_url")) if needs_url else None
        api_key_env = None
        if provider != "claude-cli":
            api_key_env = self.opts.get("--api-key-env") or _get(info, "default_api_key_env")
        if asked:
            model = _ask(self.input_fn, "Model", model, True)
            if needs_url:
                base_url = _ask(self.input_fn, "Base URL", base_url, True)
            if provider != "claude-cli":
                api_key_env = _ask(
                    self.input_fn, "API key environment variable name", api_key_env, False
                )

        keywords = _present(base_url=base_url, api_key_env=api_key_env, auth=self.opts.get("--auth"))
        if "--no-test" not in self.flags and not self.connection(provider, model, keywords):
            if asked:
                if self.input_fn("Save anyway? [y/N] ").strip().lower() not in ("y", "yes"):
                    self.out("nothing saved")
                    return provider, False
            else:
                _err("warning: saving although the connection test failed")
        try:
            self.ep.save_config(self.project / CONFIG, provider, model, **keywords)
        except ValueError as error:
            _err(f"could not save: {error}")
            return provider, True
        self.out(f"provider configured: {provider} ({model})")
        return provider, False

    def configured_provider(self, toml):
        if self.ep is None:
            return None
        try:
            return _get(self.ep.load_config(toml), "provider")
        except ValueError:
            return None

    # -- prerequisites (R-INIT-003) -------------------------------------------

    def report(self, provider):
        missing = []
        if sys.version_info < (3, 11):
            missing.append(("Python 3.11 or newer", "install Python 3.11 or newer"))
        requirements = self.root / "requirements.txt"
        if requirements.is_file():
            for line in requirements.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                name, sep, _ = line.partition("==")
                if sep:
                    try:
                        importlib.metadata.version(name.strip())
                    except importlib.metadata.PackageNotFoundError:
                        missing.append(
                            (line, f"pip install -r {self.tool_root}/requirements.txt")
                        )
        if provider == "claude-cli" and shutil.which("claude", path=self.env.get("PATH")) is None:
            missing.append(("claude on PATH", "install Claude Code and sign in"))
        for what, fix in missing:
            self.out(f"missing: {what}")
            self.out(f"  fix: {fix}")
        return bool(missing)

    # -- modes ----------------------------------------------------------------

    def init(self):
        self.skeleton()
        if "--example" in self.flags:
            self.copy_example()
        toml = self.project / CONFIG
        if toml.exists():
            self.out(f"{CONFIG} exists: provider kept")
            provider = self.configured_provider(toml)
        elif self.ep is None:
            self.out(NOT_CONFIGURED)
            provider = None
        else:
            provider, _ = self.provider_step()
        missing = self.report(provider)
        self.out("next steps:")
        self.out("  hotdocs lint")
        if "--example" in self.flags:
            self.out("  hotdocs generate comp-slugify")
        self.out("  hotdocs verify")
        self.out(f"  read {self.tool_root}/QUICKSTART.md")
        return 3 if missing else 0

    def reconfigure(self):
        if self.ep is None:
            _err(NOT_CONFIGURED)
            return 1
        _, failed = self.provider_step()
        return 1 if failed else 0

    def check(self):
        if self.ep is None:
            self.report(None)
            self.out(NOT_CONFIGURED)
            return 3
        try:
            config = self.ep.load_config(self.project / CONFIG)
        except ValueError as error:
            self.report(None)
            self.out(f"connection failed: invalid: {error}")
            return 3
        missing = self.report(_get(config, "provider"))
        if config is None:
            self.out("missing: a model provider")
            self.out("  fix: hotdocs init --reconfigure")
            return 3
        keywords = _present(
            base_url=_get(config, "base_url"),
            api_key_env=_get(config, "api_key_env"),
            auth=_get(config, "auth"),
        )
        ok = self.connection(_get(config, "provider"), _get(config, "model"), keywords)
        return 0 if ok and not missing else 3


def run(argv, *, tool_root, input_fn=None, output_fn=None, env=None, cwd=None) -> int:
    input_fn = input if input_fn is None else input_fn
    out = print if output_fn is None else output_fn
    env_given = env is not None
    env = os.environ if env is None else env
    try:
        opts, flags, dir_arg = _parse(list(argv))
        project = Path(os.getcwd() if cwd is None else cwd) / dir_arg
        job = _Init(project, tool_root, opts, flags, input_fn, out, env, env_given)
        refused = job.refusal()
        if refused:
            for line in refused:
                _err(line)
            return 1
        if ("--check" in flags or "--reconfigure" in flags) and not (project / MARKER).exists():
            _err(f"not an initialised project: {project}")
            return 1
        job.ep = _load_endpoint(job.root)
        if job.ep is not None and "--provider" in opts:
            _check_provider_flags(job.ep.PROVIDERS, opts)
    except _UsageError as error:
        return _usage(str(error))
    if "--check" in flags:
        return job.check()
    if "--reconfigure" in flags:
        return job.reconfigure()
    return job.init()


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    here = Path(__file__).resolve()
    tool_root = next(parent.parent for parent in here.parents if parent.name == "gen")
    return run(argv, tool_root=tool_root)
