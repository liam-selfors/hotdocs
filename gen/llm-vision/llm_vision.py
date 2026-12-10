"""Send one prompt with PNG images to a vision-capable model.

Resolves the provider exactly as ``llm-endpoint`` does and returns a
``VisionResponse`` dict: ``{text, model, backend, model_call_error}``.
"""

import base64
import importlib.util
import json
import os
import socket
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

SUPPORTED_PROVIDERS = ("anthropic", "openai", "openai-compatible", "claude-cli")
MAX_IMAGES = 8
MAX_IMAGE_BYTES = 5000000

_PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"

_SAFE_MODE_HINT = (
    "; sign in by running claude once in a terminal (a sandbox can keep claude "
    "from reading its saved login), or use an API key with auth = \"key\""
)
_BARE_AUTH_MESSAGE = (
    "claude command failed (auth): ANTHROPIC_API_KEY is set, so claude used it "
    "instead of your claude.ai login; unset it, or set auth = \"login\" in "
    "hotdocs.toml's [llm] table"
)


def _get(obj, key):
    if isinstance(obj, dict):
        return obj.get(key)
    return getattr(obj, key, None)


def _response(text, model, backend, error):
    return {
        "text": text,
        "model": model,
        "backend": backend,
        "model_call_error": error,
    }


def _error(category, message):
    return {"category": category, "message": message}


def _tool_root():
    here = Path(__file__).resolve()
    for parent in here.parents:
        if parent.name == "gen":
            return parent.parent
    return here.parent


def _load_llm_endpoint(repo_root):
    relative = Path("gen") / "llm-endpoint" / "llm_endpoint.py"
    path = None
    if repo_root is not None:
        candidate = Path(repo_root) / relative
        if candidate.is_file():
            path = candidate
    if path is None:
        path = _tool_root() / relative
    spec = importlib.util.spec_from_file_location("llm_endpoint", str(path))
    module = importlib.util.module_from_spec(spec)
    sys.modules["llm_endpoint"] = module
    spec.loader.exec_module(module)
    return module


def _check_images(images):
    if len(images) == 0:
        return None, "no images"
    if len(images) > MAX_IMAGES:
        return None, "at most %d images, got %d" % (MAX_IMAGES, len(images))
    contents = []
    for path in images:
        if not os.path.isfile(path):
            return None, "no such image: %s" % str(path)
        with open(path, "rb") as handle:
            data = handle.read()
        if not data.startswith(_PNG_SIGNATURE):
            return None, "not a PNG: %s" % str(path)
        if len(data) > MAX_IMAGE_BYTES:
            return None, "image too large: %s (%d bytes, at most %d)" % (
                str(path),
                len(data),
                MAX_IMAGE_BYTES,
            )
        contents.append(data)
    return contents, None


def _classify(exc):
    if isinstance(exc, urllib.error.HTTPError):
        code = exc.code
        if code in (401, 403):
            return "auth"
        if code == 429:
            return "rate_limit"
        if code in (408, 504):
            return "timeout"
        return "network"
    if isinstance(exc, (socket.timeout, TimeoutError)):
        return "timeout"
    if isinstance(exc, urllib.error.URLError) and isinstance(
        exc.reason, (socket.timeout, TimeoutError)
    ):
        return "timeout"
    return "network"


def _anthropic_image_blocks(encoded):
    return [
        {
            "type": "image",
            "source": {"type": "base64", "media_type": "image/png", "data": data},
        }
        for data in encoded
    ]


def _post(url, headers, body, timeout):
    request = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=timeout) as reply:
        return reply.read()


def _read_anthropic(raw):
    data = json.loads(raw)
    parts = []
    for block in data["content"]:
        if block["type"] == "text":
            text = block["text"]
            if not isinstance(text, str):
                raise ValueError("text is not a string")
            parts.append(text)
    return "".join(parts)


def _read_openai(raw):
    data = json.loads(raw)
    text = data["choices"][0]["message"]["content"]
    if not isinstance(text, str):
        raise ValueError("content is not a string")
    return text


def _call_http(provider, resolved, prompt, encoded, model):
    api_key_env = _get(resolved, "api_key_env")
    key = os.environ.get(api_key_env) if api_key_env else None
    if api_key_env and not key:
        return _response(
            None, model, provider, _error("auth", "%s is not set" % api_key_env)
        )
    key = key or ""
    base_url = _get(resolved, "base_url")
    resolved_model = _get(resolved, "model")
    timeout = _get(resolved, "timeout_seconds")

    if provider == "anthropic":
        url = "%s/v1/messages" % base_url
        headers = {
            "x-api-key": key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
        content = _anthropic_image_blocks(encoded)
        content.append({"type": "text", "text": prompt})
        body = {
            "model": resolved_model,
            "max_tokens": 4096,
            "messages": [{"role": "user", "content": content}],
        }
        reader = _read_anthropic
    else:
        url = "%s/chat/completions" % base_url
        headers = {
            "Authorization": "Bearer %s" % key,
            "content-type": "application/json",
        }
        content = [
            {
                "type": "image_url",
                "image_url": {"url": "data:image/png;base64,%s" % data},
            }
            for data in encoded
        ]
        content.append({"type": "text", "text": prompt})
        body = {
            "model": resolved_model,
            "max_completion_tokens": 4096,
            "messages": [{"role": "user", "content": content}],
        }
        reader = _read_openai

    try:
        raw = _post(url, headers, body, timeout)
    except Exception as exc:
        category = _classify(exc)
        message = "%s from %s" % (category, provider)
        if isinstance(exc, urllib.error.HTTPError):
            message += " HTTP %s" % exc.code
        return _response(None, model, provider, _error(category, message))

    try:
        text = reader(raw)
    except Exception:
        return _response(
            None,
            model,
            provider,
            _error("network", "unexpected reply from %s" % provider),
        )
    return _response(text, model, provider, None)


def _parse_stream(stdout):
    events = []
    for line in stdout.splitlines():
        if not line.strip():
            continue
        try:
            event = json.loads(line)
        except ValueError:
            return None
        if not isinstance(event, dict):
            return None
        events.append(event)
    if not events:
        return None
    return events


def _failure_category(text):
    lowered = text.lower()
    for category, markers in (
        ("rate_limit", ("rate limit", "rate_limit", "429")),
        ("auth", ("auth", "login", "api key", "401", "403")),
        ("timeout", ("timed out", "timeout")),
    ):
        for marker in markers:
            if marker in lowered:
                return category
    return "network"


def _detail(text):
    for line in text.splitlines():
        if line.strip():
            detail = line.strip()
            secret = os.environ.get("ANTHROPIC_API_KEY")
            if secret:
                detail = detail.replace(secret, "[redacted]")
            return detail[:200]
    return None


def _cli_failure_message(text, auth, auth_flag):
    category = _failure_category(text)
    if category == "auth" and auth is None and auth_flag == "--bare":
        return category, _BARE_AUTH_MESSAGE
    detail = _detail(text)
    if detail is None:
        message = "claude command failed (%s)" % category
    else:
        message = "claude command failed (%s): claude said: %s" % (category, detail)
    if category == "auth" and auth_flag == "--safe-mode":
        message += _SAFE_MODE_HINT
    return category, message


def _call_claude_cli(resolved, prompt, encoded, model, claude_command):
    provider = "claude-cli"
    auth = _get(resolved, "auth")
    env = dict(os.environ)
    if auth == "login":
        auth_flag = "--safe-mode"
        env.pop("ANTHROPIC_API_KEY", None)
    elif auth == "key":
        auth_flag = "--bare"
    else:
        auth_flag = "--bare" if os.environ.get("ANTHROPIC_API_KEY") else "--safe-mode"

    argv = [
        claude_command,
        "-p",
        "--model",
        _get(resolved, "model"),
        "--tools",
        "",
        "--input-format",
        "stream-json",
        "--output-format",
        "stream-json",
        "--verbose",
        auth_flag,
    ]
    content = _anthropic_image_blocks(encoded)
    content.append({"type": "text", "text": prompt})
    stdin = (
        json.dumps(
            {"type": "user", "message": {"role": "user", "content": content}}
        )
        + "\n"
    )

    try:
        completed = subprocess.run(
            argv,
            input=stdin,
            capture_output=True,
            text=True,
            timeout=_get(resolved, "timeout_seconds"),
            env=env,
        )
    except subprocess.TimeoutExpired:
        return _response(
            None, model, provider, _error("timeout", "claude command failed (timeout)")
        )
    except OSError:
        return _response(
            None, model, provider, _error("network", "claude command failed (network)")
        )

    stdout = completed.stdout or ""
    stderr = completed.stderr or ""
    events = _parse_stream(stdout)

    if events is None:
        if completed.returncode == 0:
            return _response(stdout, model, provider, None)
        failure_text = "\n".join([stdout, stderr])
    else:
        failing = [
            event
            for event in events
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
            return _response("".join(parts), model, provider, None)
        texts = [str(event.get("result") or "") for event in failing]
        texts.append(stderr)
        failure_text = "\n".join(texts)

    category, message = _cli_failure_message(failure_text, auth, auth_flag)
    return _response(None, model, provider, _error(category, message))


def complete_with_images(
    prompt,
    images,
    model,
    *,
    repo_root=None,
    claude_command="claude",
    backend=None,
):
    contents, problem = _check_images(images)
    if problem is not None:
        return _response(None, model, None, _error("invalid_request", problem))

    if backend is not None:
        try:
            text = backend(prompt, images, model)
        except Exception as exc:
            category = _classify(exc)
            return _response(
                None,
                model,
                "injected",
                _error(category, "%s from injected backend" % category),
            )
        return _response(text, model, "injected", None)

    endpoint = _load_llm_endpoint(repo_root)
    resolved = endpoint.resolve_provider(model, endpoint.load_config())
    provider = _get(resolved, "provider")
    if provider not in SUPPORTED_PROVIDERS:
        return _response(
            None,
            model,
            provider,
            _error(
                "unsupported",
                "images are not supported for provider %s" % provider,
            ),
        )

    encoded = [base64.b64encode(data).decode("ascii") for data in contents]

    if provider == "claude-cli":
        return _call_claude_cli(resolved, prompt, encoded, model, claude_command)
    return _call_http(provider, resolved, prompt, encoded, model)
