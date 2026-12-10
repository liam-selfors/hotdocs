"""Multi-turn tool loop over any provider that supports tool use."""

import dataclasses
import http.client
import importlib.util
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path


class ToolUseUnsupported(Exception):
    """Raised for a provider that does not support tool use."""


@dataclasses.dataclass
class ToolLoopResult:
    text: str
    transcript: list
    turns: int
    tool_calls: int
    stop: str
    model_call_error: dict = None

    def to_dict(self):
        return {
            "text": self.text,
            "transcript": self.transcript,
            "turns": self.turns,
            "tool_calls": self.tool_calls,
            "stop": self.stop,
            "model_call_error": self.model_call_error,
        }


_MESSAGES = {
    "auth": "authentication failed",
    "rate_limit": "rate limited",
    "timeout": "request timed out",
    "network": "request failed",
}


def _error(category):
    return {"category": category, "message": _MESSAGES[category]}


def _get(obj, key):
    if isinstance(obj, dict):
        return obj.get(key)
    return getattr(obj, key, None)


def _load_llm_endpoint(repo_root):
    rel = Path("gen") / "llm-endpoint" / "llm_endpoint.py"
    path = None
    if repo_root is not None and (Path(repo_root) / rel).exists():
        path = Path(repo_root) / rel
    if path is None:
        here = Path(os.path.abspath(__file__))
        gen_dir = next(p for p in here.parents if p.name == "gen")
        path = gen_dir.parent / rel
    spec = importlib.util.spec_from_file_location("llm_endpoint", str(path))
    module = importlib.util.module_from_spec(spec)
    sys.modules["llm_endpoint"] = module
    spec.loader.exec_module(module)
    return module


def _check_call(name, arguments, tool_names):
    if name not in tool_names:
        return "unknown tool: %s" % (name,)
    if not isinstance(arguments, dict):
        return "arguments must be a JSON object"
    return None


def _execute(execute, name, arguments):
    try:
        text, is_error = execute(name, arguments)
    except Exception as exc:
        return "tool error: %s: %s" % (type(exc).__name__, exc), True
    return text, is_error


def _status_error(code):
    if code in (401, 403):
        return _error("auth")
    if code == 429:
        return _error("rate_limit")
    if code in (408, 504):
        return _error("timeout")
    return _error("network")


def _post(url, headers, body, timeout, extract):
    request = urllib.request.Request(
        url, data=json.dumps(body).encode("utf-8"), headers=headers, method="POST"
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read()
    except urllib.error.HTTPError as exc:
        return None, _status_error(exc.code)
    except urllib.error.URLError as exc:
        if isinstance(exc.reason, (socket.timeout, TimeoutError)):
            return None, _error("timeout")
        return None, _error("network")
    except (socket.timeout, TimeoutError):
        return None, _error("timeout")
    except (OSError, http.client.HTTPException):
        return None, _error("network")
    try:
        return extract(json.loads(raw)), None
    except (ValueError, KeyError, TypeError, IndexError, AttributeError):
        return None, _error("network")


class _Anthropic:
    def __init__(self, base_url, key, model, system, prompt, tools):
        self.url = base_url.rstrip("/") + "/v1/messages"
        self.headers = {
            "x-api-key": key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
        self.model = model
        self.system = system
        self.tools = [
            {"name": t["name"], "description": t["description"],
             "input_schema": t["input_schema"]}
            for t in tools
        ]
        self.messages = [{"role": "user", "content": prompt}]

    def body(self, messages):
        return {
            "model": self.model,
            "max_tokens": 32000,
            "system": [{"type": "text", "text": self.system,
                        "cache_control": {"type": "ephemeral"}}],
            "tools": self.tools,
            "tool_choice": {"type": "auto"},
            "messages": messages,
        }

    @staticmethod
    def extract(reply):
        content = reply["content"]
        action = {
            "tool_use": "tools",
            "pause_turn": "continue",
            "max_tokens": "truncated",
            "refusal": "refusal",
        }.get(reply["stop_reason"], "end_turn")
        text = "".join(b["text"] for b in content if b["type"] == "text")
        calls = [(b["id"], b["name"], b["input"])
                 for b in content if b["type"] == "tool_use"]
        return {"role": "assistant", "content": content}, text, action, calls

    @staticmethod
    def results(results):
        blocks = []
        for call_id, text, is_error in results:
            block = {"type": "tool_result", "tool_use_id": call_id, "content": text}
            if is_error:
                block["is_error"] = True
            blocks.append(block)
        return [{"role": "user", "content": blocks}]


def _parse_arguments(raw):
    try:
        return json.loads(raw)
    except (ValueError, TypeError):
        return None


class _OpenAI:
    def __init__(self, provider, base_url, key, model, system, prompt, tools):
        self.url = base_url.rstrip("/") + "/chat/completions"
        self.headers = {"content-type": "application/json"}
        if key:
            self.headers["Authorization"] = "Bearer " + key
        self.model = model
        self.limit_key = (
            "max_completion_tokens" if provider == "openai" else "max_tokens"
        )
        self.tools = [
            {"type": "function",
             "function": {"name": t["name"], "description": t["description"],
                          "parameters": t["input_schema"]}}
            for t in tools
        ]
        self.messages = [
            {"role": "system", "content": system},
            {"role": "user", "content": prompt},
        ]

    def body(self, messages):
        return {
            "model": self.model,
            "messages": messages,
            "tools": self.tools,
            "tool_choice": "auto",
            self.limit_key: 32000,
        }

    @staticmethod
    def extract(reply):
        choice = reply["choices"][0]
        message = choice["message"]
        action = {
            "tool_calls": "tools",
            "length": "truncated",
            "content_filter": "refusal",
        }.get(choice["finish_reason"], "end_turn")
        text = message.get("content") or ""
        calls = []
        if action == "tools":
            calls = [
                (c["id"], c["function"]["name"],
                 _parse_arguments(c["function"]["arguments"]))
                for c in message.get("tool_calls") or []
            ]
        return message, text, action, calls

    @staticmethod
    def results(results):
        return [{"role": "tool", "tool_call_id": call_id, "content": text}
                for call_id, text, _ in results]


def _http_loop(adapter, tools, execute, timeout_seconds, deadline,
               max_turns, max_tool_calls):
    messages = adapter.messages
    tool_names = [t["name"] for t in tools]
    state = {"text": "", "turns": 0, "calls": 0}

    def finish(stop, error=None):
        return ToolLoopResult(state["text"], list(messages), state["turns"],
                              state["calls"], stop, error)

    while True:
        remaining = deadline - time.monotonic()
        if state["turns"] >= max_turns or remaining <= 0:
            return finish("budget_exhausted")
        state["turns"] += 1
        reply, error = _post(adapter.url, adapter.headers, adapter.body(messages),
                             min(timeout_seconds, remaining), adapter.extract)
        if error is not None:
            return finish("error", error)
        assistant, state["text"], action, calls = reply
        messages.append(assistant)
        if action == "continue":
            continue
        if action != "tools":
            return finish(action)
        results = []
        for call_id, name, arguments in calls:
            problem = _check_call(name, arguments, tool_names)
            if problem is None:
                if state["calls"] >= max_tool_calls:
                    return finish("budget_exhausted")
                state["calls"] += 1
                text, is_error = _execute(execute, name, arguments)
            else:
                text, is_error = problem, True
            results.append((call_id, text, is_error))
        if state["turns"] >= max_turns:
            return finish("budget_exhausted")
        messages.extend(adapter.results(results))


def _serve_socket(server, stop_event, tools, execute, max_tool_calls, state, lock):
    tool_names = [t["name"] for t in tools]
    while not stop_event.is_set():
        try:
            conn, _ = server.accept()
        except socket.timeout:
            continue
        except OSError:
            return
        with conn:
            with conn.makefile("rb") as stream:
                request = json.loads(stream.readline().decode("utf-8"))
            name = request.get("name")
            arguments = request.get("arguments")
            problem = _check_call(name, arguments, tool_names)
            if problem is None:
                with lock:
                    allowed = state["calls"] < max_tool_calls
                    if allowed:
                        state["calls"] += 1
                    else:
                        state["over"] = True
                if allowed:
                    text, is_error = _execute(execute, name, arguments)
                else:
                    text, is_error = "tool-call budget exhausted", True
            else:
                text, is_error = problem, True
            line = json.dumps({"text": text, "is_error": is_error}) + "\n"
            conn.sendall(line.encode("utf-8"))


def _cli_loop(system, prompt, model, tools, execute, max_turns, max_tool_calls,
              wall_seconds, claude_command):
    workdir = tempfile.mkdtemp()
    server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    stop_event = threading.Event()
    try:
        tools_path = os.path.join(workdir, "tools.json")
        with open(tools_path, "w", encoding="utf-8") as handle:
            json.dump(tools, handle)
        socket_path = os.path.join(workdir, "mcp.sock")
        server.bind(socket_path)
        server.listen()
        server.settimeout(0.2)
        config_path = os.path.join(workdir, "mcp.json")
        config = {"mcpServers": {"hotdocs": {
            "command": sys.executable,
            "args": [os.path.abspath(__file__), "--mcp-serve",
                     socket_path, tools_path],
        }}}
        with open(config_path, "w", encoding="utf-8") as handle:
            json.dump(config, handle)

        state = {"calls": 0, "over": False}
        lock = threading.Lock()
        thread = threading.Thread(
            target=_serve_socket,
            args=(server, stop_event, tools, execute, max_tool_calls, state, lock),
            daemon=True,
        )
        thread.start()

        argv = [
            claude_command, "-p", "--model", model,
            "--output-format", "stream-json", "--verbose",
            "--tools", "", "--mcp-config", config_path, "--strict-mcp-config",
            "--allowedTools",
        ]
        argv += ["mcp__hotdocs__" + t["name"] for t in tools]
        argv += [
            "--no-session-persistence",
            "--setting-sources", "",
            "--disable-slash-commands",
            "--settings", '{"autoMemoryEnabled":false,"disableAllHooks":true}',
            "--system-prompt", system,
            "--max-turns", str(max_turns),
        ]
        proc = subprocess.Popen(
            argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, cwd=workdir, text=True, encoding="utf-8",
            start_new_session=True,
        )
        killed = False
        try:
            out, _ = proc.communicate(input=prompt, timeout=wall_seconds)
        except subprocess.TimeoutExpired:
            killed = True
            os.killpg(proc.pid, signal.SIGKILL)
            out, _ = proc.communicate()

        events = []
        for line in out.splitlines():
            try:
                events.append(json.loads(line))
            except ValueError:
                continue
        result = None
        for event in events:
            if isinstance(event, dict) and event.get("type") == "result":
                result = event

        text = ""
        turns = 0
        if result is not None:
            text = result.get("result") or ""
            turns = result.get("num_turns", 0)

        error = None
        if killed or state["over"] or (
                result is not None and result.get("subtype") == "error_max_turns"):
            stop = "budget_exhausted"
        elif proc.returncode != 0 or result is None:
            stop = "error"
            error = {"category": "network", "message": "claude command failed"}
        else:
            stop = "end_turn"
        return ToolLoopResult(text, events, turns, state["calls"], stop, error)
    finally:
        stop_event.set()
        server.close()
        shutil.rmtree(workdir, ignore_errors=True)


def run_tool_loop(system, prompt, model, tools, execute, *, max_turns=40,
                  max_tool_calls=120, wall_seconds=1800.0, repo_root=None,
                  claude_command="claude"):
    endpoint = _load_llm_endpoint(repo_root)
    resolved = endpoint.resolve_provider(model, endpoint.load_config())
    provider = _get(resolved, "provider")
    if provider in ("gemini", "ollama"):
        raise ToolUseUnsupported("tool use is not supported by provider %s" % provider)
    deadline = time.monotonic() + wall_seconds
    resolved_model = _get(resolved, "model")

    if provider == "claude-cli":
        return _cli_loop(system, prompt, resolved_model, tools, execute,
                         max_turns, max_tool_calls, wall_seconds, claude_command)

    api_key_env = _get(resolved, "api_key_env")
    key = os.environ.get(api_key_env) if api_key_env else None
    if not key and provider != "openai-compatible":
        return ToolLoopResult("", [], 0, 0, "error",
                              {"category": "auth", "message": "no API key"})

    base_url = _get(resolved, "base_url")
    if provider == "anthropic":
        adapter = _Anthropic(base_url, key, resolved_model, system, prompt, tools)
    else:
        adapter = _OpenAI(provider, base_url, key, resolved_model, system,
                          prompt, tools)
    return _http_loop(adapter, tools, execute, _get(resolved, "timeout_seconds"),
                      deadline, max_turns, max_tool_calls)


def _forward(socket_path, name, arguments):
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as conn:
        conn.connect(socket_path)
        line = json.dumps({"name": name, "arguments": arguments}) + "\n"
        conn.sendall(line.encode("utf-8"))
        with conn.makefile("rb") as stream:
            reply = json.loads(stream.readline().decode("utf-8"))
    return reply["text"], reply["is_error"]


def serve_mcp(socket_path, tools_path):
    with open(tools_path, encoding="utf-8") as handle:
        tools = json.load(handle)
    for line in sys.stdin:
        if not line.strip():
            continue
        message = json.loads(line)
        if "id" not in message:
            continue
        method = message.get("method")
        params = message.get("params") or {}
        reply = {"jsonrpc": "2.0", "id": message["id"]}
        if method == "initialize":
            reply["result"] = {
                "protocolVersion": params.get("protocolVersion"),
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "hotdocs", "version": "1"},
            }
        elif method == "tools/list":
            reply["result"] = {"tools": [
                {"name": t["name"], "description": t["description"],
                 "inputSchema": t["input_schema"]}
                for t in tools
            ]}
        elif method == "tools/call":
            text, is_error = _forward(socket_path, params.get("name"),
                                      params.get("arguments", {}))
            reply["result"] = {"content": [{"type": "text", "text": text}],
                               "isError": is_error}
        else:
            reply["error"] = {"code": -32601, "message": "method not found"}
        sys.stdout.write(json.dumps(reply) + "\n")
        sys.stdout.flush()
    return 0


if __name__ == "__main__":
    sys.exit(serve_mcp(sys.argv[2], sys.argv[3]))
