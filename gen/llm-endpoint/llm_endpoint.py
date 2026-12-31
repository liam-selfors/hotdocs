"""LLM Endpoint: one vendor-agnostic transport for every model call.

Entry point: ``complete(prompt, model, **params) -> ModelResponse``.
"""

import datetime
import http.client
import json
import os
import re
import socket
import stat
import subprocess
import tempfile
import tomllib
import urllib.error
import urllib.request
import uuid
from pathlib import Path

DEFAULT_TIMEOUT_SECONDS = 600
MIN_TIMEOUT_SECONDS = 300
USER_AGENT = "hotdocs-llm-endpoint/1.0 (python urllib)"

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

_ENTRIES = ("provider", "model", "base_url", "api_key_env", "timeout_seconds", "auth")
_SECRET_WORDS = ("key", "token", "password", "passwd", "secret", "credential")
_VAR_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_LLM_HEADER = re.compile(r"^\s*\[\s*llm\s*\]\s*(#.*)?$")
_ANY_HEADER = re.compile(r"^\s*\[")

_AUTH_HINT = (
    "; sign in by running claude once in a terminal (a sandbox can keep claude "
    "from reading its saved login), or use an API key with auth = \"key\""
)
_BARE_AUTH_MESSAGE = (
    "claude command failed (auth): ANTHROPIC_API_KEY is set, so claude used it "
    "instead of your claude.ai login; unset it, or set auth = \"login\" in "
    "hotdocs.toml's [llm] table"
)


class ModelResolutionError(Exception):
    """A model identifier resolves to no usable provider (R-ENDPOINT-002)."""


def _get(obj, key, default=None):
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def _error(category, message):
    return {"category": category, "message": message}


# ---------------------------------------------------------------- config


def _looks_secret(name):
    lowered = str(name).lower()
    return any(word in lowered for word in _SECRET_WORDS)


def _valid_url(value):
    from urllib.parse import urlparse

    parsed = urlparse(value)
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


def _validate_table(table):
    if not isinstance(table, dict):
        raise ValueError("hotdocs.toml: [llm] must be a table")
    for key in table:
        if key not in _ENTRIES:
            if _looks_secret(key):
                raise ValueError(
                    f"hotdocs.toml: [llm] entry {key!r} looks like a secret; "
                    "hotdocs.toml must never hold a secret (name the environment "
                    "variable with api_key_env instead)"
                )
            raise ValueError(f"hotdocs.toml: unknown [llm] entry {key!r}")

    provider = table.get("provider")
    if provider is None:
        raise ValueError("hotdocs.toml: [llm] provider is required")
    if not isinstance(provider, str) or provider not in PROVIDERS:
        raise ValueError(
            f"hotdocs.toml: unknown provider {provider!r}; expected one of "
            + ", ".join(PROVIDERS)
        )

    model = table.get("model")
    if model is not None and not (isinstance(model, str) and model.strip()):
        raise ValueError("hotdocs.toml: [llm] model must be a non-blank string")

    base_url = table.get("base_url")
    if base_url == "":
        base_url = None
    if base_url is not None:
        if not isinstance(base_url, str) or not _valid_url(base_url):
            raise ValueError("hotdocs.toml: [llm] base_url must be an http(s) URL")

    api_key_env = table.get("api_key_env")
    if api_key_env == "":
        api_key_env = None
    if api_key_env is not None:
        if not isinstance(api_key_env, str) or not _VAR_NAME.match(api_key_env):
            raise ValueError(
                "hotdocs.toml: [llm] api_key_env must be the name of an "
                "environment variable, never the key itself"
            )
        if any(api_key_env == value for value in os.environ.values()):
            raise ValueError(
                "hotdocs.toml: [llm] api_key_env holds a value of an environment "
                "variable; it must be the variable's name, never the key itself"
            )

    timeout_seconds = table.get("timeout_seconds")
    if timeout_seconds is not None:
        if (
            isinstance(timeout_seconds, bool)
            or not isinstance(timeout_seconds, int)
            or timeout_seconds < MIN_TIMEOUT_SECONDS
        ):
            raise ValueError(
                f"hotdocs.toml: [llm] timeout_seconds must be an integer of at "
                f"least {MIN_TIMEOUT_SECONDS}"
            )

    auth = table.get("auth")
    if auth is not None:
        if provider != "claude-cli":
            raise ValueError("hotdocs.toml: [llm] auth is taken only by claude-cli")
        if auth not in ("login", "key"):
            raise ValueError('hotdocs.toml: [llm] auth must be "login" or "key"')

    if provider == "claude-cli" and (base_url is not None or api_key_env is not None):
        raise ValueError(
            "hotdocs.toml: claude-cli takes no base_url or api_key_env"
        )
    if PROVIDERS[provider]["needs_base_url"] and base_url is None:
        raise ValueError(f"hotdocs.toml: {provider} requires a base_url")

    return {
        "provider": provider,
        "model": model,
        "base_url": base_url,
        "api_key_env": api_key_env,
        "timeout_seconds": timeout_seconds,
        "auth": auth,
    }


def load_config(config_path=None):
    if config_path is None:
        named = os.environ.get("VAR_HOTDOCS_CONFIG")
        if named:
            path = Path(named)
            if not path.exists():
                raise ValueError(
                    f"VAR_HOTDOCS_CONFIG names {named}, which does not exist"
                )
        else:
            path = Path.cwd() / "hotdocs.toml"
            if not path.exists():
                return None
    else:
        path = Path(config_path)
        if not path.exists():
            return None

    try:
        data = tomllib.loads(path.read_bytes().decode("utf-8"))
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as exc:
        raise ValueError(f"{path} is not valid TOML: {exc}") from None

    table = data.get("llm")
    if table is None:
        return None
    return _validate_table(table)


def _toml_value(value):
    if isinstance(value, int):
        return str(value)
    return json.dumps(value, ensure_ascii=False)


def _llm_block(table):
    lines = ["[llm]\n"]
    for key in _ENTRIES:
        value = table[key]
        if value is not None:
            lines.append(f"{key} = {_toml_value(value)}\n")
    return "".join(lines)


def _replace_llm_table(text, block):
    lines = text.splitlines(keepends=True)
    start = None
    for index, line in enumerate(lines):
        if _LLM_HEADER.match(line):
            start = index
            break
    if start is None:
        if not text:
            return block
        separator = "" if text.endswith("\n") else "\n"
        return text + separator + "\n" + block
    end = len(lines)
    for index in range(start + 1, len(lines)):
        if _ANY_HEADER.match(lines[index]):
            end = index
            break
    rest = "".join(lines[end:])
    return "".join(lines[:start]) + block + ("\n" + rest if rest else "")


def save_config(
    config_path,
    provider,
    model,
    base_url=None,
    api_key_env=None,
    timeout_seconds=None,
    auth=None,
):
    table = {"provider": provider}
    for key, value in (
        ("model", model),
        ("base_url", base_url),
        ("api_key_env", api_key_env),
        ("timeout_seconds", timeout_seconds),
        ("auth", auth),
    ):
        if value is not None:
            table[key] = value
    validated = _validate_table(table)
    block = _llm_block(validated)

    target = os.path.realpath(os.fspath(config_path))
    directory = os.path.dirname(target)
    os.makedirs(directory, exist_ok=True)

    existed = os.path.exists(target)
    if existed:
        with open(target, encoding="utf-8", newline="") as handle:
            current = handle.read()
        mode = stat.S_IMODE(os.stat(target).st_mode)
    else:
        current = ""
        umask = os.umask(0)
        os.umask(umask)
        mode = 0o666 & ~umask

    new_text = _replace_llm_table(current, block)

    fd, tmp_path = tempfile.mkstemp(
        dir=directory, prefix="." + os.path.basename(target) + ".", suffix=".tmp"
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as handle:
            handle.write(new_text)
        os.chmod(tmp_path, mode)
        os.replace(tmp_path, target)
    except BaseException:
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)
        raise


# ------------------------------------------------------------ resolution


def parse_model(model):
    prefix, sep, rest = model.partition(":")
    if sep and prefix in PROVIDERS:
        if not rest:
            raise ModelResolutionError(
                f"model {model!r} names provider {prefix!r} but no model after it"
            )
        return prefix, rest
    return None, model


def resolve_provider(model, config=None):
    prefix, name = parse_model(model)

    if config is not None:
        table = {
            key: config.get(key)
            for key in _ENTRIES
            if config.get(key) is not None
        }
        try:
            config = _validate_table(table)
        except ValueError as exc:
            raise ModelResolutionError(str(exc)) from None

    configured = config["provider"] if config is not None else None

    if prefix is None:
        if configured is not None:
            provider = configured
        elif name.startswith("claude-"):
            provider = "claude-cli"
        else:
            raise ModelResolutionError(
                f"model {model!r} has no provider prefix and no hotdocs.toml "
                "configures one; write <provider>:<model>"
            )
    else:
        provider = prefix

    defaults = PROVIDERS[provider]
    entries = config if (config is not None and provider == configured) else {}

    base_url = entries.get("base_url") or defaults["default_base_url"]
    if defaults["needs_base_url"] and not base_url:
        raise ModelResolutionError(
            f"model {model!r} uses {provider}, which needs a base_url in hotdocs.toml"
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
    prefix, name = parse_model(model)
    if prefix is not None:
        return prefix
    if name.startswith("claude-"):
        return "anthropic"
    return None


# ------------------------------------------------------- classification


def _status_category(code):
    if code in (401, 403):
        return "auth"
    if code == 429:
        return "rate_limit"
    if code in (408, 504):
        return "timeout"
    return "network"


def _is_timeout(exc):
    if isinstance(exc, (socket.timeout, TimeoutError, subprocess.TimeoutExpired)):
        return True
    if isinstance(exc, urllib.error.URLError):
        return isinstance(exc.reason, (socket.timeout, TimeoutError))
    return False


def _classify_exception(exc, name):
    if isinstance(exc, urllib.error.HTTPError):
        return _error(_status_category(exc.code), f"HTTP {exc.code} from {name}")
    if _is_timeout(exc):
        return _error("timeout", f"{name} request timed out")
    return _error("network", f"could not reach {name}")


# ---------------------------------------------------------- HTTP adapters


def _key(env_name):
    if not env_name:
        return None
    return os.environ.get(env_name) or None


def _missing_key(env_name):
    return _error("auth", f"{env_name} is not set")


def _says_invalid_key(exc):
    try:
        body = exc.read()
    except Exception:
        return False
    if isinstance(body, bytes):
        body = body.decode("utf-8", "replace")
    lowered = str(body).lower()
    return "api key not valid" in lowered or "api_key_invalid" in lowered


def _post_json(provider, url, headers, body, timeout):
    all_headers = {"Content-Type": "application/json", "User-Agent": USER_AGENT}
    all_headers.update(headers)
    request = urllib.request.Request(
        url, data=json.dumps(body).encode("utf-8"), headers=all_headers, method="POST"
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as reply:
            raw = reply.read()
    except urllib.error.HTTPError as exc:
        category = _status_category(exc.code)
        if provider == "gemini" and exc.code == 400 and _says_invalid_key(exc):
            category = "auth"
        return None, _error(category, f"HTTP {exc.code} from {provider}")
    except (OSError, http.client.HTTPException) as exc:
        return None, _classify_exception(exc, provider)
    try:
        return json.loads(raw), None
    except (ValueError, TypeError):
        return None, _error("network", f"unreadable reply from {provider}")


def _finish(provider, data, error, extract):
    if error is not None:
        return None, error
    try:
        text = extract(data)
    except (KeyError, IndexError, TypeError, AttributeError):
        text = None
    if not isinstance(text, str) or not text:
        return None, _error("network", f"no text in reply from {provider}")
    return text, None


def _anthropic(prompt, name, resolved, params):
    key = _key(resolved["api_key_env"])
    if key is None:
        return None, _missing_key(resolved["api_key_env"])
    body = {
        "model": name,
        "max_tokens": params.get("max_tokens", 32000),
        "messages": [{"role": "user", "content": prompt}],
    }
    if "temperature" in params:
        body["temperature"] = params["temperature"]
    headers = {"x-api-key": key, "anthropic-version": "2023-06-01"}
    url = resolved["base_url"].rstrip("/") + "/v1/messages"
    data, error = _post_json("anthropic", url, headers, body, resolved["timeout_seconds"])
    return _finish(
        "anthropic",
        data,
        error,
        lambda d: "".join(
            block["text"] for block in d["content"] if block.get("type") == "text"
        ),
    )


def _openai_like(provider, prompt, name, resolved, params, key):
    body = {"model": name, "messages": [{"role": "user", "content": prompt}]}
    if "max_tokens" in params:
        field = "max_completion_tokens" if provider == "openai" else "max_tokens"
        body[field] = params["max_tokens"]
    if "temperature" in params:
        body["temperature"] = params["temperature"]
    headers = {"Authorization": f"Bearer {key}"} if key else {}
    url = resolved["base_url"].rstrip("/") + "/chat/completions"
    data, error = _post_json(provider, url, headers, body, resolved["timeout_seconds"])
    return _finish(
        provider, data, error, lambda d: d["choices"][0]["message"]["content"]
    )


def _openai(prompt, name, resolved, params):
    key = _key(resolved["api_key_env"])
    if key is None:
        return None, _missing_key(resolved["api_key_env"])
    return _openai_like("openai", prompt, name, resolved, params, key)


def _openai_compatible(prompt, name, resolved, params):
    key = _key(resolved["api_key_env"])
    return _openai_like("openai-compatible", prompt, name, resolved, params, key)


def _gemini(prompt, name, resolved, params):
    key = _key(resolved["api_key_env"])
    if key is None:
        return None, _missing_key(resolved["api_key_env"])
    if name.startswith("models/"):
        name = name[len("models/"):]
    body = {"contents": [{"role": "user", "parts": [{"text": prompt}]}]}
    generation = {}
    if "max_tokens" in params:
        generation["maxOutputTokens"] = params["max_tokens"]
    if "temperature" in params:
        generation["temperature"] = params["temperature"]
    if generation:
        body["generationConfig"] = generation
    headers = {"x-goog-api-key": key}
    url = resolved["base_url"].rstrip("/") + f"/v1beta/models/{name}:generateContent"
    data, error = _post_json("gemini", url, headers, body, resolved["timeout_seconds"])
    return _finish(
        "gemini",
        data,
        error,
        lambda d: "".join(
            part["text"]
            for part in d["candidates"][0]["content"]["parts"]
            if not part.get("thought") and "text" in part
        ),
    )


def _ollama(prompt, name, resolved, params):
    key = _key(resolved["api_key_env"])
    body = {
        "model": name,
        "messages": [{"role": "user", "content": prompt}],
        "stream": False,
    }
    options = {}
    if "max_tokens" in params:
        options["num_predict"] = params["max_tokens"]
    if "temperature" in params:
        options["temperature"] = params["temperature"]
    if "num_ctx" in params:
        options["num_ctx"] = params["num_ctx"]
    if options:
        body["options"] = options
    headers = {"Authorization": f"Bearer {key}"} if key else {}
    url = resolved["base_url"].rstrip("/") + "/api/chat"
    data, error = _post_json("ollama", url, headers, body, resolved["timeout_seconds"])
    return _finish("ollama", data, error, lambda d: d["message"]["content"])


# ------------------------------------------------------ claude-cli adapter


def _stream_events(stdout):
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


def _cli_category(text):
    lowered = text.lower()
    for category, markers in (
        ("rate_limit", ("rate limit", "rate_limit", "429")),
        ("auth", ("auth", "login", "api key", "401", "403")),
        ("timeout", ("timed out", "timeout")),
    ):
        if any(marker in lowered for marker in markers):
            return category
    return "network"


def _cli_detail(text):
    for line in text.splitlines():
        if line.strip():
            detail = line.strip()[:200]
            api_key = os.environ.get("ANTHROPIC_API_KEY")
            if api_key:
                detail = detail.replace(api_key, "[redacted]")
            return detail
    return None


def _claude_cli(prompt, name, resolved, params):
    auth = resolved.get("auth")
    env = dict(os.environ)
    if auth == "login":
        flag = "--safe-mode"
        env.pop("ANTHROPIC_API_KEY", None)
    elif auth == "key":
        flag = "--bare"
    else:
        flag = "--bare" if os.environ.get("ANTHROPIC_API_KEY") else "--safe-mode"

    args = [
        "claude", "-p", "--model", name, "--tools", "",
        "--output-format", "stream-json", "--verbose", flag,
    ]
    for param, value in params.items():
        args += ["--" + param.replace("_", "-"), str(value)]

    try:
        completed = subprocess.run(
            args,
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

    stdout = completed.stdout or ""
    stderr = completed.stderr or ""
    events = _stream_events(stdout)

    if events is not None:
        failing = [
            event for event in events
            if event.get("type") == "result" and event.get("is_error") is True
        ]
        if not failing and completed.returncode == 0:
            parts = []
            for event in events:
                if event.get("type") != "assistant":
                    continue
                for block in (event.get("message") or {}).get("content") or []:
                    if isinstance(block, dict) and block.get("type") == "text":
                        parts.append(block.get("text") or "")
            return "".join(parts), None
        texts = [str(event.get("result") or "") for event in failing]
        failure_text = "\n".join(texts + [stderr])
    else:
        if completed.returncode == 0:
            return stdout, None
        failure_text = stdout + "\n" + stderr

    category = _cli_category(failure_text)
    if category == "auth" and auth is None and flag == "--bare":
        return None, _error("auth", _BARE_AUTH_MESSAGE)
    message = f"claude command failed ({category})"
    detail = _cli_detail(failure_text)
    if detail:
        message += f": claude said: {detail}"
    if category == "auth" and flag == "--safe-mode":
        message += _AUTH_HINT
    return None, _error(category, message)


_ADAPTERS = {
    "claude-cli": _claude_cli,
    "anthropic": _anthropic,
    "openai": _openai,
    "openai-compatible": _openai_compatible,
    "gemini": _gemini,
    "ollama": _ollama,
}


# ---------------------------------------------------------------- logging


def _log_call(response):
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
    try:
        directory = Path.cwd() / ".hotdocs" / "calls"
        directory.mkdir(parents=True, exist_ok=True)
        name = now.strftime("%Y%m%dT%H%M%S%fZ") + "-" + uuid.uuid4().hex + ".json"
        (directory / name).write_text(json.dumps(record, default=str), encoding="utf-8")
    except OSError:
        pass


# ---------------------------------------------------------------- complete


def complete(prompt, model, *, backend=None, **params):
    if backend is not None:
        name = getattr(backend, "__name__", None) or type(backend).__name__
        try:
            result = backend(prompt, model, **params)
        except Exception as exc:
            text, error = None, _classify_exception(exc, name)
        else:
            name = _get(result, "backend") or name
            text = _get(result, "text")
            raw_error = _get(result, "model_call_error")
            error = None
            if raw_error is not None:
                error = {
                    "category": _get(raw_error, "category"),
                    "message": _get(raw_error, "message"),
                }
        response = {
            "text": text,
            "model": model,
            "backend": name,
            "model_call_error": error,
        }
        _log_call(response)
        return response

    try:
        config = load_config()
    except ValueError as exc:
        raise ModelResolutionError(str(exc)) from None
    resolved = resolve_provider(model, config)
    provider = resolved["provider"]
    text, error = _ADAPTERS[provider](prompt, resolved["model"], resolved, params)
    response = {
        "text": text,
        "model": model,
        "backend": provider,
        "model_call_error": error,
    }
    _log_call(response)
    return response


# ---------------------------------------------------------- setup helpers


def _claude_on_path(path_value):
    for directory in (path_value or "").split(os.pathsep):
        if not directory:
            continue
        candidate = os.path.join(directory, "claude")
        if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            return True
    return False


def detect_providers(env=None, probe_ollama=True):
    if env is None:
        env = os.environ
    entries = []
    for provider, info in PROVIDERS.items():
        key_env = info["default_api_key_env"]
        if provider == "claude-cli":
            available = _claude_on_path(env.get("PATH"))
            reason = "claude found on PATH" if available else "claude not found on PATH"
        elif provider == "openai-compatible":
            available = False
            reason = "needs a base_url"
        elif provider == "ollama":
            if probe_ollama:
                request = urllib.request.Request(
                    info["default_base_url"] + "/api/tags",
                    headers={"User-Agent": USER_AGENT},
                )
                try:
                    with urllib.request.urlopen(request, timeout=1):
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
            value = env.get(key_env)
            available = bool(value and value.strip())
            reason = f"{key_env} is set" if available else f"{key_env} is not set"
        entries.append({
            "provider": provider,
            "available": available,
            "reason": reason,
            "suggested_model": info["suggested_model"],
            "api_key_env": key_env,
        })
    return entries


def check_connection(
    provider,
    model,
    base_url=None,
    api_key_env=None,
    timeout_seconds=30,
    auth=None,
):
    if provider not in PROVIDERS:
        raise ValueError(f"unknown provider {provider!r}")
    info = PROVIDERS[provider]
    if info["needs_base_url"] and not base_url:
        raise ValueError(f"{provider} requires a base_url")
    resolved = {
        "provider": provider,
        "model": model,
        "base_url": base_url or info["default_base_url"],
        "api_key_env": api_key_env or info["default_api_key_env"],
        "timeout_seconds": timeout_seconds,
        "auth": auth,
    }
    params = {} if provider == "claude-cli" else {"max_tokens": 1024}
    _text, error = _ADAPTERS[provider]("Reply with the word ok.", model, resolved, params)
    return {"ok": error is None, "error": error}
