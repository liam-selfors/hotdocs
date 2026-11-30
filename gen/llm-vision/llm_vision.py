"""Send one prompt with PNG images to a vision-capable model."""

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

_PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
_MAX_TOKENS = 4096

_AUTH_HINT = (
    "claude command failed (auth): ANTHROPIC_API_KEY is set, so claude used it "
    "instead of your claude.ai login; unset it, or set auth = \"login\" in "
    "hotdocs.toml's [llm] table"
)


def _get(obj, key):
    if isinstance(obj, dict):
        return obj.get(key)
    return getattr(obj, key, None)


def _response(text, model, backend, category=None, message=None):
    error = None if category is None else {"category": category, "message": message}
    return {"text": text, "model": model, "backend": backend, "model_call_error": error}


def _tool_root():
    for parent in Path(__file__).resolve().parents:
        if parent.name == "gen":
            return parent.parent
    return Path(__file__).resolve().parent


def _load_endpoint(repo_root):
    rel = Path("gen") / "llm-endpoint" / "llm_endpoint.py"
    path = _tool_root() / rel
    if repo_root is not None and (Path(repo_root) / rel).is_file():
        path = Path(repo_root) / rel
    spec = importlib.util.spec_from_file_location("llm_endpoint", str(path))
    module = importlib.util.module_from_spec(spec)
    sys.modules["llm_endpoint"] = module
    spec.loader.exec_module(module)
    return module


def _check_images(images):
    if not images:
        return None, "no images"
    if len(images) > MAX_IMAGES:
        return None, f"at most {MAX_IMAGES} images, got {len(images)}"
    datas = []
    for image in images:
        path = Path(image)
        if not path.is_file():
            return None, f"no such image: {str(image)}"
        data = path.read_bytes()
        if not data.startswith(_PNG_MAGIC):
            return None, f"not a PNG: {str(image)}"
        if len(data) > MAX_IMAGE_BYTES:
            return None, (
                f"image too large: {str(image)} ({len(data)} bytes, "
                f"at most {MAX_IMAGE_BYTES})"
            )
        datas.append(base64.b64encode(data).decode("ascii"))
    return datas, None


def _is_timeout(exc):
    return isinstance(exc, (socket.timeout, TimeoutError))


def _classify(exc):
    if isinstance(exc, urllib.error.HTTPError):
        if exc.code in (401, 403):
            return "auth"
        if exc.code == 429:
            return "rate_limit"
        if exc.code in (408, 504):
            return "timeout"
        return "network"
    if _is_timeout(exc):
        return "timeout"
    if isinstance(exc, urllib.error.URLError) and _is_timeout(exc.reason):
        return "timeout"
    return "network"


def _anthropic_blocks(datas):
    return [
        {
            "type": "image",
            "source": {"type": "base64", "media_type": "image/png", "data": data},
        }
        for data in datas
    ]


def _anthropic_text(reply):
    return "".join(
        block["text"] for block in reply["content"] if block.get("type") == "text"
    )


def _openai_text(reply):
    text = reply["choices"][0]["message"]["content"]
    if not isinstance(text, str):
        raise TypeError("content is not a string")
    return text


def _http_call(provider, resolved, prompt, datas, model):
    model_name = _get(resolved, "model")
    base_url = str(_get(resolved, "base_url") or "").rstrip("/")
    api_key_env = _get(resolved, "api_key_env")
    timeout = _get(resolved, "timeout_seconds")

    if api_key_env and not os.environ.get(api_key_env):
        return _response(None, model, provider, "auth", f"{api_key_env} is not set")
    key = os.environ.get(api_key_env) if api_key_env else ""

    if provider == "anthropic":
        url = base_url + "/v1/messages"
        headers = {
            "x-api-key": key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
        content = _anthropic_blocks(datas) + [{"type": "text", "text": prompt}]
        body = {
            "model": model_name,
            "max_tokens": _MAX_TOKENS,
            "messages": [{"role": "user", "content": content}],
        }
        extract = _anthropic_text
    else:
        url = base_url + "/chat/completions"
        headers = {
            "Authorization": f"Bearer {key}",
            "content-type": "application/json",
        }
        content = [
            {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{data}"}}
            for data in datas
        ] + [{"type": "text", "text": prompt}]
        body = {
            "model": model_name,
            "max_completion_tokens": _MAX_TOKENS,
            "messages": [{"role": "user", "content": content}],
        }
        extract = _openai_text

    request = urllib.request.Request(
        url, data=json.dumps(body).encode("utf-8"), headers=headers, method="POST"
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as reply:
            raw = reply.read()
    except urllib.error.HTTPError as exc:
        category = _classify(exc)
        return _response(
            None, model, provider, category, f"{category} from {provider} HTTP {exc.code}"
        )
    except Exception as exc:  # noqa: BLE001 - every failure becomes model_call_error
        category = _classify(exc)
        return _response(None, model, provider, category, f"{category} from {provider}")

    try:
        text = extract(json.loads(raw))
    except (ValueError, KeyError, TypeError, IndexError, AttributeError):
        return _response(
            None, model, provider, "network", f"unexpected reply from {provider}"
        )
    return _response(text, model, provider)


def _parse_stream(stdout):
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


def _failure_category(text):
    text = text.lower()
    for category, markers in (
        ("rate_limit", ("rate limit", "rate_limit", "429")),
        ("auth", ("auth", "login", "api key", "401", "403")),
        ("timeout", ("timed out", "timeout")),
    ):
        if any(marker in text for marker in markers):
            return category
    return "network"


def _cli_call(resolved, prompt, datas, model, claude_command):
    provider = "claude-cli"
    auth = _get(resolved, "auth")
    timeout = _get(resolved, "timeout_seconds")

    env = dict(os.environ)
    if auth == "login":
        flag = "--safe-mode"
        env.pop("ANTHROPIC_API_KEY", None)
    elif auth == "key":
        flag = "--bare"
    else:
        flag = "--bare" if os.environ.get("ANTHROPIC_API_KEY") else "--safe-mode"

    argv = [
        claude_command, "-p", "--model", _get(resolved, "model"), "--tools", "",
        "--input-format", "stream-json", "--output-format", "stream-json",
        "--verbose", flag,
    ]
    content = _anthropic_blocks(datas) + [{"type": "text", "text": prompt}]
    stdin = json.dumps(
        {"type": "user", "message": {"role": "user", "content": content}}
    ) + "\n"

    try:
        proc = subprocess.run(
            argv, input=stdin, capture_output=True, text=True, env=env, timeout=timeout
        )
    except subprocess.TimeoutExpired:
        return _response(
            None, model, provider, "timeout", "claude command failed (timeout)"
        )
    except OSError:
        return _response(
            None, model, provider, "network", "claude command failed (network)"
        )

    stdout = proc.stdout or ""
    stderr = proc.stderr or ""
    events = _parse_stream(stdout)

    if events is None:
        if proc.returncode == 0:
            return _response(stdout, model, provider)
        failure_text = stdout + "\n" + stderr
    else:
        texts = []
        errors = []
        for event in events:
            kind = event.get("type")
            if kind == "assistant":
                message = event.get("message")
                blocks = message.get("content") if isinstance(message, dict) else None
                for block in blocks if isinstance(blocks, list) else []:
                    if isinstance(block, dict) and block.get("type") == "text":
                        texts.append(str(block.get("text", "")))
            elif kind == "result" and event.get("is_error"):
                errors.append(str(event.get("result") or ""))
        if not errors and proc.returncode == 0:
            return _response("".join(texts), model, provider)
        failure_text = "\n".join(errors) + "\n" + stderr

    category = _failure_category(failure_text)
    message = f"claude command failed ({category})"
    if category == "auth" and auth is None and flag == "--bare":
        message = _AUTH_HINT
    return _response(None, model, provider, category, message)


def complete_with_images(prompt, images, model, *, repo_root=None,
                         claude_command="claude", backend=None):
    images = list(images)
    datas, problem = _check_images(images)
    if problem is not None:
        return _response(None, model, None, "invalid_request", problem)

    if backend is not None:
        try:
            text = backend(prompt, images, model)
        except Exception as exc:  # noqa: BLE001 - every failure becomes model_call_error
            category = _classify(exc)
            return _response(
                None, model, "injected", category, f"{category} from injected backend"
            )
        return _response(text, model, "injected")

    endpoint = _load_endpoint(repo_root)
    resolved = endpoint.resolve_provider(model, endpoint.load_config())
    provider = _get(resolved, "provider")

    if provider not in SUPPORTED_PROVIDERS:
        return _response(
            None, model, provider, "unsupported",
            f"images are not supported for provider {provider}",
        )
    if provider == "claude-cli":
        return _cli_call(resolved, prompt, datas, model, claude_command)
    return _http_call(provider, resolved, prompt, datas, model)
