"""Vendor-agnostic transport for every model call the pipeline makes.

One entry point, ``complete(prompt, model, **params)``, resolves a model
identifier to one of six provider adapters, makes exactly one bounded
call, logs one record under ``.hotdocs/calls/`` and returns a plain
``ModelResponse`` dict.  The setup helpers ``hotdocs init`` builds on
(``PROVIDERS``, ``load_config``, ``save_config``, ``detect_providers``,
``check_connection``) live here too.
"""

import json
import os
import re
import shutil
import socket
import subprocess
import tomllib
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_TIMEOUT_SECONDS = 600
MIN_TIMEOUT_SECONDS = 300

USER_AGENT = "hotdocs-llm-endpoint/1.0 (spec-driven pipeline transport)"

PROVIDERS = {
    "claude-cli": {
        "default_base_url": None,
        "default_api_key_env": None,
        "needs_base_url": False,
        "suggested_model": "claude-sonnet-5",
    },
    "anthropic": {
        "default_base_url": "https://api.anthropic.com",
        "default_api_key_env": "ANTHROPIC_API_KEY",
        "needs_base_url": False,
        "suggested_model": "claude-sonnet-5",
    },
    "openai": {
        "default_base_url": "https://api.openai.com/v1",
        "default_api_key_env": "OPENAI_API_KEY",
        "needs_base_url": False,
        "suggested_model": "gpt-6-astra",
    },
    "openai-compatible": {
        "default_base_url": None,
        "default_api_key_env": None,
        "needs_base_url": True,
        "suggested_model": "",
    },
    "gemini": {
        "default_base_url": "https://generativelanguage.googleapis.com",
        "default_api_key_env": "GEMINI_API_KEY",
        "needs_base_url": False,
        "suggested_model": "gemini-4-argon",
    },
    "ollama": {
        "default_base_url": "http://localhost:11434",
        "default_api_key_env": None,
        "needs_base_url": False,
        "suggested_model": "llama3.2",
    },
}

_ENTRY_ORDER = ("provider", "model", "base_url", "api_key_env", "timeout_seconds", "auth")
_SECRET_MARKERS = ("key", "token", "password", "passwd", "secret", "credential")
_ENV_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_LLM_HEADER = re.compile(r"^\s*\[\s*llm\s*\]\s*(#.*)?$")

_STATIC_MESSAGES = {
    "auth": "authentication failed",
    "rate_limit": "rate limited by backend",
    "timeout": "request timed out",
    "network": "network error",
}

_CLI_MARKERS = (
    ("rate_limit", ("rate limit", "rate_limit", "429")),
    ("auth", ("auth", "login", "api key", "401", "403")),
    ("timeout", ("timed out", "timeout")),
)

_CLI_LOGIN_HINT = (
    "; sign in by running claude once in a terminal (a sandbox can keep claude "
    "from reading its saved login), or use an API key with auth = \"key\""
)
_CLI_BARE_KEY_MESSAGE = (
    "claude command failed (auth): ANTHROPIC_API_KEY is set, so claude used it "
    "instead of your claude.ai login; unset it, or set auth = \"login\" in "
    "hotdocs.toml's [llm] table"
)


class ModelResolutionError(Exception):
    """A model identifier resolves to no usable provider (R-ENDPOINT-002)."""


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------


def _get(obj, key):
    """Dual dict-or-attribute access."""
    if isinstance(obj, dict):
        return obj.get(key)
    return getattr(obj, key, None)


def _error(category, message=None):
    return {"category": category, "message": message or _STATIC_MESSAGES[category]}


def _classify_exception(exc):
    """Classify an exception the way HTTP failures are classified."""
    if isinstance(exc, urllib.error.HTTPError):
        code = exc.code
        if code in (401, 403):
            category = "auth"
        elif code == 429:
            category = "rate_limit"
        elif code in (408, 504):
            category = "timeout"
        else:
            category = "network"
        return _error(category, f"{code} from backend")
    if isinstance(exc, urllib.error.URLError):
        if isinstance(exc.reason, (socket.timeout, TimeoutError)):
            return _error("timeout")
        return _error("network")
    if isinstance(exc, (socket.timeout, TimeoutError)):
        return _error("timeout")
    return _error("network")


# ---------------------------------------------------------------------------
# Resolution (R-ENDPOINT-002)
# ---------------------------------------------------------------------------


def parse_model(model):
    """Split an identifier into (provider, model); provider None for a bare name."""
    prefix, sep, rest = model.partition(":")
    if sep and prefix in PROVIDERS:
        if not rest:
            raise ModelResolutionError(
                f"model identifier '{model}' names provider '{prefix}' but no model after it"
            )
        return prefix, rest
    return None, model


def resolve_provider(model, config=None):
    """Resolve an identifier under a configuration to a provider and its settings."""
    prefix, name = parse_model(model)
    cfg = config or {}
    configured = cfg.get("provider")
    provider = prefix or configured
    if provider is None:
        if not name.startswith("claude-"):
            raise ModelResolutionError(
                f"model '{model}' names no provider and no hotdocs.toml configures one; "
                "write it as <provider>:<model> or set [llm] provider in hotdocs.toml"
            )
        provider = "claude-cli"
    entries = cfg if provider == configured else {}
    defaults = PROVIDERS[provider]
    base_url = entries.get("base_url") or defaults["default_base_url"]
    if defaults["needs_base_url"] and not base_url:
        raise ModelResolutionError(
            f"model '{model}' uses provider '{provider}', which needs a base_url in hotdocs.toml"
        )
    return {
        "provider": provider,
        "model": name,
        "base_url": base_url,
        "api_key_env": entries.get("api_key_env") or defaults["default_api_key_env"],
        "timeout_seconds": entries.get("timeout_seconds") or DEFAULT_TIMEOUT_SECONDS,
        "auth": entries.get("auth"),
    }


def resolve_backend_name(model):
    """Kept only for compatibility: a bare claude-* name gives "anthropic"."""
    provider, name = parse_model(model)
    if provider:
        return provider
    return "anthropic" if name.startswith("claude-") else None


# ---------------------------------------------------------------------------
# HTTP providers (R-ENDPOINT-003, -004, -005, -008)
# ---------------------------------------------------------------------------


def _read_key(resolved):
    name = resolved.get("api_key_env")
    return os.environ.get(name) if name else None


def _missing_key(resolved):
    name = resolved.get("api_key_env")
    return _error("auth", f"{name} is not set; set it to the provider's API key")


def _post(provider, url, headers, body, timeout):
    all_headers = {"Content-Type": "application/json", "User-Agent": USER_AGENT}
    all_headers.update(headers)
    request = urllib.request.Request(
        url, data=json.dumps(body).encode("utf-8"), headers=all_headers, method="POST"
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as reply:
            raw = reply.read()
    except urllib.error.HTTPError as exc:
        if provider == "gemini" and exc.code == 400:
            text = exc.read().decode("utf-8", "replace").lower()
            if "api key not valid" in text:
                return None, _error("auth", "400 from backend: API key not valid")
        return None, _classify_exception(exc)
    except OSError as exc:
        return None, _classify_exception(exc)
    try:
        return json.loads(raw), None
    except ValueError:
        return None, _error("network", "unreadable reply body")


def _run_http(provider, url, headers, body, timeout, extract):
    data, err = _post(provider, url, headers, body, timeout)
    if err is not None:
        return None, err
    try:
        text = extract(data)
    except (KeyError, IndexError, TypeError, AttributeError):
        text = None
    if not isinstance(text, str) or not text:
        return None, _error("network", "reply held no text")
    return text, None


def _messages(prompt):
    return [{"role": "user", "content": prompt}]


def _anthropic(prompt, resolved, params):
    key = _read_key(resolved)
    if not key:
        return None, _missing_key(resolved)
    body = {
        "model": resolved["model"],
        "max_tokens": params.get("max_tokens", 32000),
        "messages": _messages(prompt),
    }
    if "temperature" in params:
        body["temperature"] = params["temperature"]
    headers = {"x-api-key": key, "anthropic-version": "2023-06-01"}
    url = resolved["base_url"].rstrip("/") + "/v1/messages"

    def extract(data):
        return "".join(b["text"] for b in data["content"] if b.get("type") == "text")

    return _run_http("anthropic", url, headers, body, resolved["timeout_seconds"], extract)


def _openai_extract(data):
    return data["choices"][0]["message"]["content"]


def _openai_style(provider, prompt, resolved, params, key, tokens_field):
    body = {"model": resolved["model"], "messages": _messages(prompt)}
    if "max_tokens" in params:
        body[tokens_field] = params["max_tokens"]
    if "temperature" in params:
        body["temperature"] = params["temperature"]
    headers = {"Authorization": f"Bearer {key}"} if key else {}
    url = resolved["base_url"].rstrip("/") + "/chat/completions"
    return _run_http(provider, url, headers, body, resolved["timeout_seconds"], _openai_extract)


def _openai(prompt, resolved, params):
    key = _read_key(resolved)
    if not key:
        return None, _missing_key(resolved)
    return _openai_style("openai", prompt, resolved, params, key, "max_completion_tokens")


def _openai_compatible(prompt, resolved, params):
    return _openai_style(
        "openai-compatible", prompt, resolved, params, _read_key(resolved), "max_tokens"
    )


def _gemini(prompt, resolved, params):
    key = _read_key(resolved)
    if not key:
        return None, _missing_key(resolved)
    name = resolved["model"].removeprefix("models/")
    generation = {}
    if "max_tokens" in params:
        generation["maxOutputTokens"] = params["max_tokens"]
    if "temperature" in params:
        generation["temperature"] = params["temperature"]
    body = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": generation,
    }
    headers = {"x-goog-api-key": key}
    url = resolved["base_url"].rstrip("/") + f"/v1beta/models/{name}:generateContent"

    def extract(data):
        parts = data["candidates"][0]["content"]["parts"]
        return "".join(p.get("text", "") for p in parts if not p.get("thought"))

    return _run_http("gemini", url, headers, body, resolved["timeout_seconds"], extract)


def _ollama(prompt, resolved, params):
    key = _read_key(resolved)
    options = {}
    if "max_tokens" in params:
        options["num_predict"] = params["max_tokens"]
    if "temperature" in params:
        options["temperature"] = params["temperature"]
    if "num_ctx" in params:
        options["num_ctx"] = params["num_ctx"]
    body = {
        "model": resolved["model"],
        "messages": _messages(prompt),
        "stream": False,
        "options": options,
    }
    headers = {"Authorization": f"Bearer {key}"} if key else {}
    url = resolved["base_url"].rstrip("/") + "/api/chat"

    def extract(data):
        return data["message"]["content"]

    return _run_http("ollama", url, headers, body, resolved["timeout_seconds"], extract)


# ---------------------------------------------------------------------------
# claude-cli provider (specs/architecture/claude-cli-adapter.md)
# ---------------------------------------------------------------------------


def _parse_stream(stdout):
    """The stream's events, or None when standard output is not that stream."""
    lines = [line for line in stdout.splitlines() if line.strip()]
    if not lines:
        return None
    events = []
    for line in lines:
        try:
            event = json.loads(line)
        except ValueError:
            return None
        if not isinstance(event, dict):
            return None
        events.append(event)
    return events


def _claude_failure(text, flag, auth):
    lowered = text.lower()
    category = "network"
    for name, markers in _CLI_MARKERS:
        if any(marker in lowered for marker in markers):
            category = name
            break
    if category == "auth" and auth is None and flag == "--bare":
        return _error("auth", _CLI_BARE_KEY_MESSAGE)
    message = f"claude command failed ({category})"
    detail = next((line.strip() for line in text.splitlines() if line.strip()), "")
    if detail:
        detail = detail[:200]
        key = os.environ.get("ANTHROPIC_API_KEY")
        if key:
            detail = detail.replace(key, "[redacted]")
        message += f": claude said: {detail}"
    if category == "auth" and flag == "--safe-mode":
        message += _CLI_LOGIN_HINT
    return _error(category, message)


def _claude_cli(prompt, resolved, params):
    auth = resolved.get("auth")
    env = dict(os.environ)
    if auth == "login":
        flag = "--safe-mode"
        env.pop("ANTHROPIC_API_KEY", None)
    elif auth == "key":
        flag = "--bare"
    else:
        flag = "--bare" if os.environ.get("ANTHROPIC_API_KEY") else "--safe-mode"
    command = [
        "claude", "-p", "--model", resolved["model"], "--tools", "",
        "--output-format", "stream-json", "--verbose", flag,
    ]
    for name, value in params.items():
        command += ["--" + name.replace("_", "-"), str(value)]
    try:
        proc = subprocess.run(
            command,
            input=prompt,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=resolved["timeout_seconds"],
            env=env,
        )
    except subprocess.TimeoutExpired:
        return None, _error("timeout", "claude command failed (timeout)")
    except OSError:
        return None, _error("network", "claude command failed (network)")

    stdout = proc.stdout or ""
    stderr = proc.stderr or ""
    events = _parse_stream(stdout)
    if events is None:
        if proc.returncode == 0:
            return stdout, None
        return None, _claude_failure(stdout + "\n" + stderr, flag, auth)

    failing = [e for e in events if e.get("type") == "result" and e.get("is_error")]
    if failing or proc.returncode != 0:
        text = "\n".join([str(e.get("result", "")) for e in failing] + [stderr])
        return None, _claude_failure(text, flag, auth)
    texts = [
        block.get("text", "")
        for event in events
        if event.get("type") == "assistant"
        for block in (event.get("message") or {}).get("content") or []
        if isinstance(block, dict) and block.get("type") == "text"
    ]
    return "".join(texts), None


_ADAPTERS = {
    "claude-cli": _claude_cli,
    "anthropic": _anthropic,
    "openai": _openai,
    "openai-compatible": _openai_compatible,
    "gemini": _gemini,
    "ollama": _ollama,
}


# ---------------------------------------------------------------------------
# Entry point (R-ENDPOINT-001) and call log (R-ENDPOINT-006)
# ---------------------------------------------------------------------------


def _write_call_record(response):
    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "model": response["model"],
        "backend": response["backend"],
    }
    if response["model_call_error"] is None:
        record["text_present"] = response["text"] is not None
    else:
        record["model_call_error"] = response["model_call_error"]
    directory = Path.cwd() / ".hotdocs" / "calls"
    directory.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    path = directory / f"{stamp}-{uuid.uuid4().hex}.json"
    path.write_text(json.dumps(record), encoding="utf-8")


def complete(prompt, model, *, backend=None, **params):
    """Make one model call and return a ModelResponse dict."""
    if backend is None:
        try:
            config = load_config()
        except ValueError as exc:
            raise ModelResolutionError(str(exc)) from exc
        resolved = resolve_provider(model, config)
        backend_name = resolved["provider"]
        text, error = _ADAPTERS[backend_name](prompt, resolved, params)
    else:
        try:
            reply = backend(prompt, model, **params)
        except Exception as exc:
            backend_name = getattr(backend, "__name__", type(backend).__name__)
            text, error = None, _classify_exception(exc)
        else:
            backend_name = _get(reply, "backend")
            text = _get(reply, "text")
            raw_error = _get(reply, "model_call_error")
            error = None
            if raw_error is not None:
                text = None
                error = {
                    "category": _get(raw_error, "category"),
                    "message": _get(raw_error, "message"),
                }
    response = {
        "text": text if error is None else None,
        "model": model,
        "backend": backend_name,
        "model_call_error": error,
    }
    _write_call_record(response)
    return response


# ---------------------------------------------------------------------------
# Configuration (R-ENDPOINT-007)
# ---------------------------------------------------------------------------


def _validate(table):
    """Validate an [llm] table; return it with every entry present (None when unset)."""
    for key in table:
        if key in _ENTRY_ORDER:
            continue
        if any(marker in key.lower() for marker in _SECRET_MARKERS):
            raise ValueError(
                f"[llm] entry '{key}' looks like a secret: hotdocs.toml must never hold a "
                "secret; name the environment variable that holds it in api_key_env"
            )
        raise ValueError(f"unknown [llm] entry '{key}'")

    provider = table.get("provider")
    if provider not in PROVIDERS:
        raise ValueError(
            f"[llm] provider must be one of {', '.join(PROVIDERS)}, not {provider!r}"
        )

    model = table.get("model")
    if model is not None and not (isinstance(model, str) and model.strip()):
        raise ValueError("[llm] model must be a string with a non-space character")

    base_url = table.get("base_url") or None
    if base_url is not None and not (
        isinstance(base_url, str) and base_url.startswith(("http://", "https://"))
    ):
        raise ValueError("[llm] base_url must be an http(s) URL")

    api_key_env = table.get("api_key_env") or None
    if api_key_env is not None:
        if not (isinstance(api_key_env, str) and _ENV_NAME.match(api_key_env)):
            raise ValueError(
                "[llm] api_key_env must be the NAME of an environment variable, "
                "never the key itself"
            )
        if any(value == api_key_env for value in os.environ.values()):
            raise ValueError(
                "[llm] api_key_env looks like a pasted key: it must be the NAME of an "
                "environment variable, never the key itself"
            )

    timeout = table.get("timeout_seconds")
    if timeout is not None and not (isinstance(timeout, int) and timeout >= MIN_TIMEOUT_SECONDS):
        raise ValueError(
            f"[llm] timeout_seconds must be an integer of at least {MIN_TIMEOUT_SECONDS}"
        )

    auth = table.get("auth")
    if auth is not None:
        if provider != "claude-cli":
            raise ValueError("[llm] auth is taken only by the claude-cli provider")
        if auth not in ("login", "key"):
            raise ValueError('[llm] auth must be "login" or "key"')

    if provider == "claude-cli" and (base_url is not None or api_key_env is not None):
        raise ValueError("[llm] the claude-cli provider takes no base_url or api_key_env")

    if PROVIDERS[provider]["needs_base_url"] and base_url is None:
        raise ValueError(f"[llm] provider '{provider}' needs a base_url")

    return {
        "provider": provider,
        "model": model,
        "base_url": base_url,
        "api_key_env": api_key_env,
        "timeout_seconds": timeout,
        "auth": auth,
    }


def load_config(config_path=None):
    """Return the validated [llm] table, or None when there is none."""
    if config_path is None:
        named = os.environ.get("VAR_HOTDOCS_CONFIG")
        if named:
            path = Path(named)
            if not path.is_file():
                raise ValueError(
                    f"VAR_HOTDOCS_CONFIG names {path}, which does not exist"
                )
        else:
            path = Path.cwd() / "hotdocs.toml"
    else:
        path = Path(config_path)
    if not path.is_file():
        return None
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as exc:
        raise ValueError(f"{path} is not valid TOML: {exc}") from exc
    table = data.get("llm")
    if table is None:
        return None
    return _validate(table)


def _toml_value(value):
    if isinstance(value, int):
        return str(value)
    return json.dumps(value)


def save_config(config_path, provider, model, base_url=None, api_key_env=None,
                timeout_seconds=None, auth=None):
    """Validate, then write the [llm] table, keeping the rest of the file."""
    given = {
        "provider": provider,
        "model": model,
        "base_url": base_url,
        "api_key_env": api_key_env,
        "timeout_seconds": timeout_seconds,
        "auth": auth,
    }
    table = _validate({k: v for k, v in given.items() if v is not None})
    block = ["[llm]"] + [
        f"{key} = {_toml_value(table[key])}" for key in _ENTRY_ORDER if table[key] is not None
    ]

    path = Path(config_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    start = next((i for i, line in enumerate(lines) if _LLM_HEADER.match(line)), None)
    if start is None:
        out = lines + ([""] if lines else []) + block
    else:
        end = start + 1
        while end < len(lines) and not lines[end].lstrip().startswith("["):
            end += 1
        out = lines[:start] + block + ([""] if end < len(lines) else []) + lines[end:]
    path.write_text("\n".join(out) + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------
# Setup helpers (R-ENDPOINT-009)
# ---------------------------------------------------------------------------


def detect_providers(env=None, probe_ollama=True):
    """One entry per provider saying whether it looks usable now."""
    env = os.environ if env is None else env
    found = []
    for name, info in PROVIDERS.items():
        key_env = info["default_api_key_env"]
        if name == "claude-cli":
            available = shutil.which("claude", path=env.get("PATH", "")) is not None
            reason = "claude found on PATH" if available else "claude not found on PATH"
        elif name == "openai-compatible":
            available = False
            reason = "needs a base_url"
        elif name == "ollama":
            if probe_ollama:
                url = info["default_base_url"] + "/api/tags"
                try:
                    with urllib.request.urlopen(urllib.request.Request(url), timeout=1):
                        pass
                    available = True
                    reason = "Ollama server answered"
                except Exception:
                    available = False
                    reason = "no Ollama server answered"
            else:
                available = False
                reason = "Ollama server not probed"
        else:
            available = bool(env.get(key_env, "").strip())
            reason = f"{key_env} is set" if available else f"{key_env} is not set"
        found.append({
            "provider": name,
            "available": available,
            "reason": reason,
            "suggested_model": info["suggested_model"],
            "api_key_env": key_env,
        })
    return found


def check_connection(provider, model, base_url=None, api_key_env=None,
                     timeout_seconds=30, auth=None):
    """Send one tiny real completion and report {ok, error}; never logged."""
    if provider not in PROVIDERS:
        raise ValueError(f"unknown provider {provider!r}")
    defaults = PROVIDERS[provider]
    if defaults["needs_base_url"] and not base_url:
        raise ValueError(f"provider '{provider}' needs a base_url")
    resolved = {
        "provider": provider,
        "model": model,
        "base_url": base_url or defaults["default_base_url"],
        "api_key_env": api_key_env or defaults["default_api_key_env"],
        "timeout_seconds": timeout_seconds,
        "auth": auth,
    }
    params = {} if provider == "claude-cli" else {"max_tokens": 1024}
    _text, error = _ADAPTERS[provider]("Reply with the word ok.", resolved, params)
    return {"ok": error is None, "error": error}
