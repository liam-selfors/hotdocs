"""llm-endpoint: one vendor-agnostic transport for every model call.

`complete(prompt, model, **params)` resolves a model identifier to one of
six providers (R-ENDPOINT-002/003), makes exactly one bounded call
(R-ENDPOINT-004), logs it under `.hotdocs/calls/` (R-ENDPOINT-006) and
returns a `ModelResponse` dict. Setup helpers for `hotdocs init` live
here too (R-ENDPOINT-007/009).
"""

from __future__ import annotations

import datetime
import json
import os
import re
import shutil
import socket
import subprocess
import tomllib
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

DEFAULT_TIMEOUT_SECONDS = 600
MIN_TIMEOUT_SECONDS = 300
USER_AGENT = "hotdocs-llm-endpoint/1.0 (python-urllib)"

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

_CONFIG_KEYS = ("provider", "model", "base_url", "api_key_env", "timeout_seconds", "auth")
_SECRET_MARKERS = ("key", "token", "password", "passwd", "secret", "credential")
_VAR_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_LLM_HEADER = re.compile(r"^\s*\[\s*llm\s*\]\s*(#.*)?$")
_TABLE_HEADER = re.compile(r"^\s*\[")

_SAFE_MODE_HINT = (
    "; sign in by running claude once in a terminal (a sandbox can keep claude "
    'from reading its saved login), or use an API key with auth = "key"'
)
_BARE_KEY_MESSAGE = (
    "claude command failed (auth): ANTHROPIC_API_KEY is set, so claude used it "
    "instead of your claude.ai login; unset it, or set auth = \"login\" in "
    "hotdocs.toml's [llm] table"
)


class ModelResolutionError(Exception):
    """A model identifier resolves to no usable provider (R-ENDPOINT-002)."""


# ---------------------------------------------------------------------------
# Resolution (R-ENDPOINT-002)
# ---------------------------------------------------------------------------


def parse_model(model: str) -> tuple[str | None, str]:
    """Split an identifier into (provider, model); provider None for a bare name."""
    head, sep, rest = model.partition(":")
    if sep and head in PROVIDERS:
        if not rest:
            raise ModelResolutionError(
                f"model identifier {model!r} names provider {head!r} but no model after it"
            )
        return head, rest
    return None, model


def resolve_provider(model: str, config: dict | None = None) -> dict:
    """Resolve an identifier under `config` to a provider and its settings."""
    provider, name = parse_model(model)
    configured = (config or {}).get("provider")
    if configured is not None and configured not in PROVIDERS:
        raise ModelResolutionError(
            f"hotdocs.toml configures unknown provider {configured!r}"
        )
    if provider is None:
        if configured is not None:
            provider = configured
        elif name.startswith("claude-"):
            provider = "claude-cli"
        else:
            raise ModelResolutionError(
                f"model {model!r} names no provider: write it as <provider>:<model> "
                "or configure a provider in hotdocs.toml"
            )
    entry = PROVIDERS[provider]
    settings = config if provider == configured else {}
    base_url = settings.get("base_url") or entry["default_base_url"]
    if entry["needs_base_url"] and not base_url:
        raise ModelResolutionError(
            f"provider {provider!r} needs a base_url in hotdocs.toml's [llm] table"
        )
    return {
        "provider": provider,
        "model": name,
        "base_url": base_url,
        "api_key_env": settings.get("api_key_env") or entry["default_api_key_env"],
        "timeout_seconds": settings.get("timeout_seconds") or DEFAULT_TIMEOUT_SECONDS,
        "auth": settings.get("auth"),
    }


def resolve_backend_name(model: str) -> str:
    """Compatibility only: `"anthropic"` for a bare `claude-*` name."""
    provider, name = parse_model(model)
    if provider is not None:
        return provider
    if name.startswith("claude-"):
        return "anthropic"
    raise ModelResolutionError(f"model {model!r} names no provider")


# ---------------------------------------------------------------------------
# Entry point (R-ENDPOINT-001)
# ---------------------------------------------------------------------------


def complete(prompt: str, model: str, *, backend=None, **params) -> dict:
    """Make one model call and return a ModelResponse dict."""
    if backend is not None:
        backend_name, text, error = _call_injected(backend, prompt, model, params)
    else:
        try:
            config = load_config()
        except ValueError as exc:
            raise ModelResolutionError(str(exc)) from None
        resolved = resolve_provider(model, config)
        backend_name = resolved["provider"]
        text, error = _dispatch(resolved, prompt, params)
    response = {
        "text": text if error is None else None,
        "model": model,
        "backend": backend_name,
        "model_call_error": error,
    }
    _write_call_record(response)
    return response


def _read(obj, key):
    if isinstance(obj, dict):
        return obj.get(key)
    return getattr(obj, key, None)


def _call_injected(backend, prompt, model, params):
    name = getattr(backend, "__name__", None) or type(backend).__name__
    try:
        result = backend(prompt, model, **params)
    except Exception as exc:
        return name, None, _classify_exception(exc)
    name = _read(result, "backend") or name
    error = _read(result, "model_call_error")
    if error:
        return name, None, {
            "category": _read(error, "category"),
            "message": _read(error, "message"),
        }
    text = _read(result, "text")
    if text is None:
        return name, None, _error("network", "no text in reply")
    return name, text, None


def _write_call_record(response: dict) -> None:
    now = datetime.datetime.now(datetime.timezone.utc)
    record = {
        "timestamp": now.isoformat(),
        "model": response["model"],
        "backend": response["backend"],
    }
    if response["model_call_error"] is None:
        record["text_present"] = response["text"] is not None
    else:
        record["model_call_error"] = response["model_call_error"]
    calls = Path.cwd() / ".hotdocs" / "calls"
    calls.mkdir(parents=True, exist_ok=True)
    stamp = now.strftime("%Y%m%dT%H%M%S%fZ")
    (calls / f"{stamp}-{uuid.uuid4().hex}.json").write_text(
        json.dumps(record), encoding="utf-8"
    )


def _dispatch(resolved: dict, prompt: str, params: dict):
    return _ADAPTERS[resolved["provider"]](resolved, prompt, params)


def _error(category: str, message: str) -> dict:
    return {"category": category, "message": message}


def _classify_exception(exc: BaseException) -> dict:
    if isinstance(exc, urllib.error.HTTPError):
        code = exc.code
        if code in (401, 403):
            return _error("auth", f"{code} from backend")
        if code == 429:
            return _error("rate_limit", f"{code} from backend")
        if code in (408, 504):
            return _error("timeout", f"{code} from backend")
        return _error("network", f"{code} from backend")
    if isinstance(exc, (socket.timeout, TimeoutError)) or (
        isinstance(exc, urllib.error.URLError)
        and isinstance(exc.reason, (socket.timeout, TimeoutError))
    ):
        return _error("timeout", "request timed out")
    return _error("network", "connection to backend failed")


# ---------------------------------------------------------------------------
# HTTP providers (R-ENDPOINT-008)
# ---------------------------------------------------------------------------


def _post(url: str, headers: dict, body: dict, timeout, provider: str):
    request = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "User-Agent": USER_AGENT, **headers},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as reply:
            raw = reply.read()
    except urllib.error.HTTPError as exc:
        if provider == "gemini" and exc.code == 400 and _says_invalid_key(exc):
            return None, _error("auth", "API key not valid")
        return None, _classify_exception(exc)
    except Exception as exc:
        return None, _classify_exception(exc)
    try:
        return json.loads(raw), None
    except ValueError:
        return None, _error("network", "unreadable reply from backend")


def _says_invalid_key(exc: urllib.error.HTTPError) -> bool:
    try:
        body = exc.read()
    except Exception:
        body = b""
    return b"api key not valid" in body.lower()


def _answer(data, extract):
    try:
        text = extract(data)
    except (KeyError, IndexError, TypeError, AttributeError):
        text = None
    if not isinstance(text, str) or not text:
        return None, _error("network", "no text in reply")
    return text, None


def _key(resolved: dict):
    var = resolved["api_key_env"]
    return var, (os.environ.get(var) if var else None)


def _missing_key(var: str) -> dict:
    return _error("auth", f"no API key: environment variable {var} is not set")


def _base(resolved: dict) -> str:
    return resolved["base_url"].rstrip("/")


def _anthropic(resolved, prompt, params):
    var, key = _key(resolved)
    if not key:
        return None, _missing_key(var)
    body = {
        "model": resolved["model"],
        "max_tokens": params.get("max_tokens", 32000),
        "messages": [{"role": "user", "content": prompt}],
    }
    if "temperature" in params:
        body["temperature"] = params["temperature"]
    headers = {"x-api-key": key, "anthropic-version": "2023-06-01"}
    data, error = _post(
        _base(resolved) + "/v1/messages", headers, body, resolved["timeout_seconds"], "anthropic"
    )
    if error:
        return None, error
    return _answer(
        data,
        lambda d: "".join(b["text"] for b in d["content"] if b.get("type") == "text"),
    )


def _chat_completions(resolved, prompt, params, key, token_field, provider):
    body = {"model": resolved["model"], "messages": [{"role": "user", "content": prompt}]}
    if "max_tokens" in params:
        body[token_field] = params["max_tokens"]
    if "temperature" in params:
        body["temperature"] = params["temperature"]
    headers = {"Authorization": f"Bearer {key}"} if key else {}
    data, error = _post(
        _base(resolved) + "/chat/completions", headers, body, resolved["timeout_seconds"], provider
    )
    if error:
        return None, error
    return _answer(data, lambda d: d["choices"][0]["message"]["content"])


def _openai(resolved, prompt, params):
    var, key = _key(resolved)
    if not key:
        return None, _missing_key(var)
    return _chat_completions(resolved, prompt, params, key, "max_completion_tokens", "openai")


def _openai_compatible(resolved, prompt, params):
    _, key = _key(resolved)
    return _chat_completions(resolved, prompt, params, key, "max_tokens", "openai-compatible")


def _gemini(resolved, prompt, params):
    var, key = _key(resolved)
    if not key:
        return None, _missing_key(var)
    model = resolved["model"].removeprefix("models/")
    body = {"contents": [{"role": "user", "parts": [{"text": prompt}]}]}
    generation = {}
    if "max_tokens" in params:
        generation["maxOutputTokens"] = params["max_tokens"]
    if "temperature" in params:
        generation["temperature"] = params["temperature"]
    if generation:
        body["generationConfig"] = generation
    data, error = _post(
        f"{_base(resolved)}/v1beta/models/{model}:generateContent",
        {"x-goog-api-key": key},
        body,
        resolved["timeout_seconds"],
        "gemini",
    )
    if error:
        return None, error
    return _answer(
        data,
        lambda d: "".join(
            p["text"]
            for p in d["candidates"][0]["content"]["parts"]
            if "text" in p and not p.get("thought")
        ),
    )


def _ollama(resolved, prompt, params):
    _, key = _key(resolved)
    options = {}
    if "max_tokens" in params:
        options["num_predict"] = params["max_tokens"]
    if "temperature" in params:
        options["temperature"] = params["temperature"]
    if "num_ctx" in params:
        options["num_ctx"] = params["num_ctx"]
    body = {
        "model": resolved["model"],
        "messages": [{"role": "user", "content": prompt}],
        "stream": False,
    }
    if options:
        body["options"] = options
    headers = {"Authorization": f"Bearer {key}"} if key else {}
    data, error = _post(
        _base(resolved) + "/api/chat", headers, body, resolved["timeout_seconds"], "ollama"
    )
    if error:
        return None, error
    return _answer(data, lambda d: d["message"]["content"])


# ---------------------------------------------------------------------------
# claude-cli provider (specs/architecture/claude-cli-adapter.md)
# ---------------------------------------------------------------------------


def _claude_category(text: str) -> str:
    lowered = text.lower()
    for category, markers in (
        ("rate_limit", ("rate limit", "rate_limit", "429")),
        ("auth", ("auth", "login", "api key", "401", "403")),
        ("timeout", ("timed out", "timeout")),
    ):
        if any(marker in lowered for marker in markers):
            return category
    return "network"


def _claude_failure(text: str, auth, flag: str) -> dict:
    category = _claude_category(text)
    if category == "auth" and auth is None and flag == "--bare":
        return _error("auth", _BARE_KEY_MESSAGE)
    line = next((ln.strip() for ln in text.splitlines() if ln.strip()), "")
    detail = line[:200]
    secret = os.environ.get("ANTHROPIC_API_KEY")
    if secret:
        detail = detail.replace(secret, "[redacted]")
    message = f"claude command failed ({category})"
    if detail:
        message += f": claude said: {detail}"
    if category == "auth" and flag == "--safe-mode":
        message += _SAFE_MODE_HINT
    return _error(category, message)


def _parse_stream(stdout: str):
    lines = [ln for ln in stdout.splitlines() if ln.strip()]
    if not lines:
        return None
    events = []
    for ln in lines:
        try:
            event = json.loads(ln)
        except ValueError:
            return None
        if not isinstance(event, dict):
            return None
        events.append(event)
    return events


def _claude_cli(resolved, prompt, params):
    auth = resolved["auth"]
    env = dict(os.environ)
    if auth == "login":
        flag = "--safe-mode"
        env.pop("ANTHROPIC_API_KEY", None)
    elif auth == "key":
        flag = "--bare"
    else:
        flag = "--bare" if os.environ.get("ANTHROPIC_API_KEY") else "--safe-mode"
    args = [
        "claude", "-p", "--model", resolved["model"], "--tools", "",
        "--output-format", "stream-json", "--verbose", flag,
    ]
    for name, value in params.items():
        args += ["--" + name.replace("_", "-"), str(value)]
    try:
        run = subprocess.run(
            args,
            input=prompt,
            capture_output=True,
            text=True,
            timeout=resolved["timeout_seconds"],
            env=env,
        )
    except subprocess.TimeoutExpired:
        return None, _error("timeout", "claude command failed (timeout)")
    except OSError:
        return None, _error("network", "claude command failed (network)")
    stdout, stderr = run.stdout or "", run.stderr or ""
    events = _parse_stream(stdout)
    if events is None:
        if run.returncode == 0:
            return stdout, None
        return None, _claude_failure(stdout + "\n" + stderr, auth, flag)
    parts, failing = [], []
    for event in events:
        if event.get("type") == "assistant":
            for block in (event.get("message") or {}).get("content") or []:
                if isinstance(block, dict) and block.get("type") == "text":
                    parts.append(block.get("text") or "")
        elif event.get("type") == "result" and event.get("is_error"):
            failing.append(str(event.get("result") or ""))
    if run.returncode == 0 and not failing:
        return "".join(parts), None
    return None, _claude_failure("\n".join(failing + [stderr]), auth, flag)


_ADAPTERS = {
    "claude-cli": _claude_cli,
    "anthropic": _anthropic,
    "openai": _openai,
    "openai-compatible": _openai_compatible,
    "gemini": _gemini,
    "ollama": _ollama,
}


# ---------------------------------------------------------------------------
# Configuration (R-ENDPOINT-007)
# ---------------------------------------------------------------------------


def _validate(table: dict) -> dict:
    for name in table:
        lowered = str(name).lower()
        if name != "api_key_env" and any(m in lowered for m in _SECRET_MARKERS):
            raise ValueError(
                f"hotdocs.toml's [llm] entry {name!r} looks like a secret: hotdocs.toml "
                "must never hold a secret; keep the key in an environment variable "
                "and name that variable with api_key_env"
            )
        if name not in _CONFIG_KEYS:
            raise ValueError(f"unknown entry {name!r} in hotdocs.toml's [llm] table")

    provider = table.get("provider")
    if not isinstance(provider, str) or provider not in PROVIDERS:
        raise ValueError(
            "hotdocs.toml's [llm] provider must be one of: " + ", ".join(PROVIDERS)
        )
    model = table.get("model")
    if not isinstance(model, str) or not model.strip():
        raise ValueError("hotdocs.toml's [llm] model is required")

    base_url = table.get("base_url") or None
    if base_url is not None:
        if provider == "claude-cli":
            raise ValueError("provider claude-cli takes no base_url")
        parsed = urllib.parse.urlparse(base_url) if isinstance(base_url, str) else None
        if parsed is None or parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise ValueError("hotdocs.toml's [llm] base_url must be an http(s) URL")
    if PROVIDERS[provider]["needs_base_url"] and base_url is None:
        raise ValueError(f"provider {provider} requires a base_url")

    api_key_env = table.get("api_key_env") or None
    if api_key_env is not None:
        if provider == "claude-cli":
            raise ValueError("provider claude-cli takes no api_key_env")
        if not isinstance(api_key_env, str) or not _VAR_NAME.match(api_key_env):
            raise ValueError(
                "api_key_env must be the NAME of an environment variable, "
                "never the key itself"
            )
        if api_key_env in os.environ.values():
            raise ValueError(
                "api_key_env looks like a pasted key: it must name the environment "
                "variable holding the key, never the key itself"
            )

    timeout = table.get("timeout_seconds")
    if timeout is not None and (
        not isinstance(timeout, int) or isinstance(timeout, bool) or timeout < MIN_TIMEOUT_SECONDS
    ):
        raise ValueError(
            f"hotdocs.toml's [llm] timeout_seconds must be an integer of at least "
            f"{MIN_TIMEOUT_SECONDS}"
        )

    auth = table.get("auth")
    if auth is not None:
        if provider != "claude-cli":
            raise ValueError("only provider claude-cli takes auth")
        if auth not in ("login", "key"):
            raise ValueError('hotdocs.toml\'s [llm] auth must be "login" or "key"')

    return {
        "provider": provider,
        "model": model,
        "base_url": base_url,
        "api_key_env": api_key_env,
        "timeout_seconds": timeout,
        "auth": auth,
    }


def load_config(config_path: Path | None = None) -> dict | None:
    """Return the validated [llm] table, or None when there is none."""
    if config_path is None:
        named = os.environ.get("VAR_HOTDOCS_CONFIG")
        if named:
            config_path = Path(named)
            if not config_path.is_file():
                raise ValueError(f"VAR_HOTDOCS_CONFIG names {named}, which does not exist")
        else:
            config_path = Path.cwd() / "hotdocs.toml"
    config_path = Path(config_path)
    if not config_path.is_file():
        return None
    try:
        data = tomllib.loads(config_path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as exc:
        raise ValueError(f"{config_path} is not valid TOML: {exc}") from None
    if "llm" not in data:
        return None
    table = data["llm"]
    if not isinstance(table, dict):
        raise ValueError(f"{config_path}: [llm] must be a table")
    return _validate(table)


def _toml_value(value) -> str:
    if isinstance(value, int):
        return str(value)
    return json.dumps(value, ensure_ascii=False)


def save_config(
    config_path: Path,
    provider: str,
    model: str,
    base_url: str | None = None,
    api_key_env: str | None = None,
    timeout_seconds: int | None = None,
    auth: str | None = None,
) -> None:
    """Validate, then replace only the [llm] table of `config_path`."""
    table = _validate(
        {
            "provider": provider,
            "model": model,
            "base_url": base_url,
            "api_key_env": api_key_env,
            "timeout_seconds": timeout_seconds,
            "auth": auth,
        }
    )
    path = Path(config_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    block = ["[llm]"] + [
        f"{name} = {_toml_value(value)}" for name, value in table.items() if value is not None
    ]
    start = next((i for i, line in enumerate(lines) if _LLM_HEADER.match(line)), None)
    if start is None:
        if lines and lines[-1].strip():
            lines.append("")
        lines += block
    else:
        end = next(
            (i for i in range(start + 1, len(lines)) if _TABLE_HEADER.match(lines[i])),
            len(lines),
        )
        lines[start:end] = block + ([""] if end < len(lines) else [])
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------
# Setup helpers (R-ENDPOINT-009)
# ---------------------------------------------------------------------------


def _probe_ollama(base_url: str) -> bool:
    request = urllib.request.Request(
        base_url.rstrip("/") + "/api/tags", headers={"User-Agent": USER_AGENT}
    )
    try:
        with urllib.request.urlopen(request, timeout=1) as reply:
            reply.read()
    except Exception:
        return False
    return True


def detect_providers(env: dict | None = None, probe_ollama: bool = True) -> list[dict]:
    """Say, per provider, whether it looks usable now."""
    env = os.environ if env is None else env
    found = []
    for name, entry in PROVIDERS.items():
        var = entry["default_api_key_env"]
        if name == "claude-cli":
            available = shutil.which("claude", path=env.get("PATH") or "") is not None
            reason = "claude found on PATH" if available else "claude not found on PATH"
        elif name == "openai-compatible":
            available, reason = False, "needs a base_url"
        elif name == "ollama":
            base = entry["default_base_url"]
            available = bool(probe_ollama) and _probe_ollama(base)
            if not probe_ollama:
                reason = "not probed"
            elif available:
                reason = f"Ollama server answering at {base}"
            else:
                reason = f"no Ollama server answering at {base}"
        else:
            available = bool((env.get(var) or "").strip())
            reason = f"{var} is set" if available else f"{var} is not set"
        found.append(
            {
                "provider": name,
                "available": available,
                "reason": reason,
                "suggested_model": entry["suggested_model"],
                "api_key_env": var,
            }
        )
    return found


def check_connection(
    provider: str,
    model: str,
    base_url: str | None = None,
    api_key_env: str | None = None,
    timeout_seconds: int = 30,
    auth: str | None = None,
) -> dict:
    """Send one tiny real completion; never logged as a pipeline call."""
    if provider not in PROVIDERS:
        raise ValueError(f"unknown provider {provider!r}")
    entry = PROVIDERS[provider]
    base = base_url or entry["default_base_url"]
    if entry["needs_base_url"] and not base:
        raise ValueError(f"provider {provider} requires a base_url")
    resolved = {
        "provider": provider,
        "model": model,
        "base_url": base,
        "api_key_env": api_key_env or entry["default_api_key_env"],
        "timeout_seconds": timeout_seconds,
        "auth": auth,
    }
    params = {} if provider == "claude-cli" else {"max_tokens": 1024}
    _, error = _dispatch(resolved, "Reply with the single word: ok", params)
    return {"ok": error is None, "error": error}
