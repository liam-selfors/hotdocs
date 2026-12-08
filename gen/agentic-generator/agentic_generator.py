"""Agentic generation: the model works through tools in a sandbox holding
only its spec bundle, writing and running its own code and tests, until it
calls ``finish``."""

import hashlib
import importlib.util
import json
import os
import re
import resource
import secrets
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

AGENT_PROMPT_VERSION = "agent-v2"
CONTAINER_ENGINES = ("podman", "docker")

_ENGINE_MINIMUMS = {"podman": (4, 0), "docker": (24, 0)}
_RESULT_LIMIT = 8192
_CONTENT_LIMIT = 524288
_FILE_LIMIT = 200
_RUN_SECONDS = 60
_NO_ENGINE = "no container engine available: code is not run"
_VERSION_SCRIPT = (
    "import sys, pytest; print('%d.%d' % sys.version_info[:2]); print(pytest.__version__)"
)

_TOOL_SPECS = (
    ("list_files", ("path",),
     "List every file at any depth under the directory `path` (relative to the sandbox "
     "root, e.g. `bundle`), one path per line, relative to the sandbox root."),
    ("read_file", ("path",),
     "Read the file at `path` (relative to the sandbox root, e.g. `bundle/01-spec.md`)."),
    ("write_file", ("path", "content"),
     "Write `content` exactly as given to `path` under `work/` or `scratch/`, "
     "making parent directories."),
    ("delete_file", ("path",),
     "Delete the file at `path` under `work/` or `scratch/`."),
    ("check_import", (),
     "Import your module from `work/` and report the exit code and output."),
    ("run_scratch_tests", (),
     "Run pytest over `scratch/` with `work/` importable and report the exit code and output."),
    ("finish", ("summary",),
     "Call when you are done; `work/` is then taken as your output."),
)
_TOOL_ARGS = {name: args for name, args, _ in _TOOL_SPECS}


def _get(obj, key, default=None):
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def _tool_root():
    here = Path(os.path.abspath(__file__))
    return next(d.parent for d in here.parents if d.name == "gen")


def _load(base, slug, module):
    rel = Path("gen") / slug
    directory = base / rel
    if not directory.is_dir():
        directory = _tool_root() / rel
    path = directory / f"{module}.py"
    digest = hashlib.sha256(str(path).encode("utf-8")).hexdigest()[:12]
    name = f"_hotdocs_agentic_{module}_{digest}"
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def _engine_run(args, timeout):
    try:
        return subprocess.run(args, capture_output=True, text=True, errors="replace",
                               timeout=timeout)
    except subprocess.TimeoutExpired:
        return None


def _find_engine():
    for name in CONTAINER_ENGINES:
        path = shutil.which(name)
        if path is None:
            continue
        version = _engine_run([path, "--version"], 30)
        if version is None or version.returncode != 0:
            continue
        words = version.stdout.split()
        kind = words[0].lower() if words else ""
        match = re.search(r"[0-9]+(\.[0-9]+)+", version.stdout)
        if kind not in _ENGINE_MINIMUMS or match is None:
            continue
        numbers = tuple(int(n) for n in match.group(0).split(".")[:2])
        if numbers < _ENGINE_MINIMUMS[kind]:
            continue
        info = _engine_run([path, "info"], 30)
        if info is None or info.returncode != 0:
            continue
        return path, kind
    return None


def _make_image(engine, kind, python, base):
    probe = subprocess.run([python, "-I", "-c", _VERSION_SCRIPT], capture_output=True,
                           text=True, errors="replace")
    py_version, pytest_version = probe.stdout.split()[:2]
    text = (f"FROM docker.io/library/python:{py_version}-slim\n"
            f"RUN pip install --no-cache-dir pytest=={pytest_version}\n")
    lock_path = base / "environments" / "python" / "requirements.lock"
    lock = b""
    if lock_path.is_file():
        lock = lock_path.read_bytes()
        text += ("COPY requirements.lock /tmp/requirements.lock\n"
                 "RUN pip install --no-cache-dir -r /tmp/requirements.lock\n")
    tag = ("localhost/hotdocs-agent:"
           + hashlib.sha256(text.encode("utf-8") + lock).hexdigest()[:12])
    inspect = _engine_run([engine, "image", "inspect", tag], 30)
    if inspect is not None and inspect.returncode == 0:
        return tag, None
    build_dir = tempfile.mkdtemp()
    try:
        Path(build_dir, "Containerfile").write_text(text, encoding="utf-8")
        if lock_path.is_file():
            Path(build_dir, "requirements.lock").write_bytes(lock)
        build = subprocess.run(
            [engine, "build", "--tag", tag, "--file", f"{build_dir}/Containerfile", build_dir],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
        if build.returncode != 0:
            lines = [line.strip() for line in build.stdout.splitlines() if line.strip()]
            return tag, (lines[-1] if lines else f"{kind} exited {build.returncode}")
        return tag, None
    finally:
        shutil.rmtree(build_dir, ignore_errors=True)


def _policy_options():
    path = Path(os.path.abspath(__file__)).parent / "sandbox" / "policy.txt"
    options = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            options.append(line)
    return options


def _limit_child():
    resource.setrlimit(resource.RLIMIT_CPU, (_RUN_SECONDS, _RUN_SECONDS))
    resource.setrlimit(resource.RLIMIT_NOFILE, (256, 256))


class _Runner:
    def __init__(self, level, engine, tag, python, root):
        self.level = level
        self.engine = engine
        self.tag = tag
        self.python = python
        self.root = root
        self.live = set()

    def run(self, rest):
        if self.level == "none":
            return _NO_ENGINE, True
        if self.level == "unisolated":
            return self._run_host(rest), False
        return self._run_container(rest), False

    def _run_host(self, rest):
        tmp = os.path.join(self.root, "tmp")
        env = {
            "PATH": "/usr/bin:/bin",
            "HOME": tmp,
            "TMPDIR": tmp,
            "PYTHONPATH": os.path.join(self.root, "work"),
            "PYTHONDONTWRITEBYTECODE": "1",
        }
        proc = subprocess.Popen([self.python, *rest], cwd=self.root, env=env,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                text=True, errors="replace", preexec_fn=_limit_child)
        try:
            out = proc.communicate(timeout=_RUN_SECONDS)[0]
        except subprocess.TimeoutExpired:
            proc.kill()
            out = proc.communicate()[0]
            return f"timeout\n{out}"
        return f"{proc.returncode}\n{out}"

    def _run_container(self, rest):
        name = "hotdocs-" + secrets.token_hex(6)
        if self.level == "podman":
            user = "--userns=keep-id"
        else:
            user = f"--user={os.getuid()}:{os.getgid()}"
        args = [self.engine, "run", "--rm", "--name", name, "--pull=never",
                *_policy_options(), user,
                f"--volume={self.root}/bundle:/sandbox/bundle:ro",
                f"--volume={self.root}/work:/sandbox/work",
                f"--volume={self.root}/scratch:/sandbox/scratch",
                f"--volume={self.root}/tmp:/sandbox/tmp",
                "--workdir=/sandbox",
                "--env=HOME=/sandbox/tmp",
                "--env=TMPDIR=/sandbox/tmp",
                "--env=PYTHONPATH=/sandbox/work",
                "--env=PYTHONDONTWRITEBYTECODE=1",
                self.tag, "python", *rest]
        self.live.add(name)
        proc = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                text=True, errors="replace")
        try:
            out = proc.communicate(timeout=_RUN_SECONDS)[0]
        except subprocess.TimeoutExpired:
            self._remove(name)
            proc.kill()
            out = proc.communicate()[0]
            return f"timeout\n{out}"
        self.live.discard(name)
        return f"{proc.returncode}\n{out}"

    def _remove(self, name):
        _engine_run([self.engine, "rm", "--force", name], 30)
        self.live.discard(name)

    def cleanup(self):
        for name in list(self.live):
            self._remove(name)


class _Sandbox:
    def __init__(self, root, module, runner):
        self.root = root
        self.module = module
        self.runner = runner
        self.finished = False

    def execute(self, name, arguments):
        try:
            text, is_error = self._dispatch(name, arguments)
        except Exception as exc:  # execute never raises
            text, is_error = f"{name} failed: {exc}", True
        if len(text) > _RESULT_LIMIT:
            text = text[:_RESULT_LIMIT] + "\n[truncated]"
        return text, is_error

    def _resolve(self, path, allowed):
        if path == "" or os.path.isabs(path):
            return None
        parts = path.split("/")
        if ".." in parts or parts[0] not in allowed:
            return None
        current = self.root
        for part in parts:
            current = os.path.join(current, part)
            if os.path.islink(current):
                return None
        full = os.path.join(self.root, *parts)
        real = os.path.realpath(full)
        if real != self.root and not real.startswith(self.root + os.sep):
            return None
        return full

    def _count_files(self):
        total = 0
        for top in ("work", "scratch"):
            for _, _, files in os.walk(os.path.join(self.root, top)):
                total += len(files)
        return total

    def _dispatch(self, name, arguments):
        if self.finished:
            return "already finished", True
        if name not in _TOOL_ARGS:
            return f"bad call: unknown tool {name}", True
        for arg in _TOOL_ARGS[name]:
            if not isinstance(arguments.get(arg), str):
                return f"bad call: missing {arg}", True
        target = None
        if "path" in _TOOL_ARGS[name]:
            path = arguments["path"]
            if name in ("write_file", "delete_file"):
                allowed = ("work", "scratch")
            else:
                allowed = ("bundle", "work", "scratch")
            target = self._resolve(path, allowed)
            if target is None:
                return f"path not allowed: {path}", True
        if name == "list_files":
            if not os.path.isdir(target):
                return f"not found: {path}", True
            found = []
            for dirpath, _, files in os.walk(target):
                for file_name in files:
                    rel = os.path.relpath(os.path.join(dirpath, file_name), self.root)
                    found.append(rel.replace(os.sep, "/"))
            return "\n".join(sorted(found)), False
        if name == "read_file":
            if not os.path.isfile(target):
                return f"not found: {path}", True
            with open(target, "rb") as handle:
                return handle.read().decode("utf-8", errors="replace"), False
        if name == "write_file":
            data = arguments["content"].encode("utf-8")
            if len(data) > _CONTENT_LIMIT:
                return f"too large: {path} is {len(data)} bytes, limit {_CONTENT_LIMIT}", True
            if not os.path.lexists(target) and self._count_files() + 1 > _FILE_LIMIT:
                return f"too many files: limit {_FILE_LIMIT}", True
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with open(target, "wb") as handle:
                handle.write(data)
            return f"wrote {path}", False
        if name == "delete_file":
            if not os.path.isfile(target):
                return f"not found: {path}", True
            os.remove(target)
            return f"deleted {path}", False
        if name == "check_import":
            return self.runner.run(["-c", f"import {self.module}"])
        if name == "run_scratch_tests":
            return self.runner.run(["-m", "pytest", "-q", "-p", "no:cacheprovider",
                                    "--noconftest", "scratch"])
        self.finished = True
        return "finished", False


def _tools():
    return [
        {
            "name": name,
            "description": description,
            "input_schema": {
                "type": "object",
                "properties": {arg: {"type": "string"} for arg in args},
                "required": list(args),
            },
        }
        for name, args, description in _TOOL_SPECS
    ]


def _declared_assets(base, slug):
    path = base / "specs" / "components" / slug / "component.md"
    if not path.is_file():
        return []
    lines = path.read_text(encoding="utf-8").splitlines()
    front = []
    if lines and lines[0].strip() == "---":
        for line in lines[1:]:
            if line.strip() == "---":
                break
            front.append(line)
    for line in front:
        if line.startswith("assets:"):
            inner = line[line.index("[") + 1:line.index("]")]
            items = [item.strip() for item in inner.split(",") if item.strip()]
            return [item.split(":", 1)[1].strip() for item in items]
    return []


def _section_slug(title):
    return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")


def _system_text(module, assets):
    if assets:
        asset_text = ", plus each asset path the component declares: " + ", ".join(
            f"`work/{path}`" for path in assets)
    else:
        asset_text = " (the component declares no asset files)"
    return (
        "You are generating one software component inside a sandbox directory. "
        "Its layout, with every path relative to the sandbox root:\n"
        "- `bundle/`: the component's spec bundle, one read-only Markdown file per section.\n"
        f"- `work/`: your only output. It must hold `{module}.py` or `{module}/__init__.py`"
        f"{asset_text}, and no other non-.py file.\n"
        "- `scratch/`: your own tests. It is discarded when you finish.\n"
        "- `tmp/`: temporary files for code you run.\n"
        "You have no other access: no network, no repository, no files outside this "
        "directory, only the tools you are given. `check_import` imports "
        f"`{module}` from `work/`; `run_scratch_tests` runs pytest over `scratch/`. "
        "When you are done, call the tool `finish`."
    )


def _prompt_text(names):
    listing = "\n".join(f"- `{name}`" for name in names)
    return (
        "Your spec bundle is in these files, in order:\n"
        f"{listing}\n\n"
        "Read them all with `read_file` before writing anything. Then write the component "
        "under `work/`, test it under `scratch/`, and call `finish` when done."
    )


def generate_agentic(bundle, model, retry_feedback=None, *, repo_root=None,
                     allow_unisolated_exec=False, max_turns=40, max_tool_calls=120,
                     wall_seconds=1800.0, claude_command="claude"):
    base = Path(repo_root) if repo_root is not None else Path.cwd()
    generator = _load(base, "generator", "generator")
    component_id = bundle["component_id"]

    def make_result(**changes):
        fields = {
            "component_id": component_id,
            "spec_bundle_hash": bundle["spec_bundle_hash"],
            "model": model,
            "prompt_version": AGENT_PROMPT_VERSION,
            "cache_hit": False,
            "files": {},
            "model_call_error": None,
            "refused": None,
            "retry_feedback": retry_feedback,
            "mode": "agentic",
            "transcript_sha256": None,
            "turns": 0,
            "tool_calls": 0,
            "isolation": None,
        }
        fields.update(changes)
        return generator.GenerationResult(**fields)

    reason = generator.check_write_allowed(bundle, repo_root)
    if reason is not None:
        return make_result(refused=reason)
    category, messages = generator.check_asset_environment(component_id, repo_root)
    if category is not None:
        return make_result(model_call_error={"category": category,
                                             "message": "\n".join(messages)})

    python_adapter = _load(base, "kind-python", "kind_python")
    python = _get(python_adapter.provision(repo_root), "interpreter")

    level = "none"
    engine = None
    tag = None
    found = _find_engine()
    if found is not None:
        engine, kind = found
        tag, failure = _make_image(engine, kind, python, base)
        if failure is not None:
            return make_result(model_call_error={
                "category": "environment",
                "message": f"agentic sandbox: image build failed: {failure}",
            })
        level = kind
    elif allow_unisolated_exec:
        level = "unisolated"

    slug = component_id[len("comp-"):] if component_id.startswith("comp-") else component_id
    module = slug.replace("-", "_")

    root = os.path.realpath(tempfile.mkdtemp(prefix="hotdocs-agent-"))
    bundle_dir = os.path.join(root, "bundle")
    runner = _Runner(level, engine, tag, python, root)
    try:
        for directory in ("bundle", "work", "scratch", "tmp"):
            os.mkdir(os.path.join(root, directory))
        sections = generator.render_prompt_sections(bundle, retry_feedback)
        names = []
        for position, (title, text) in enumerate(sections, start=1):
            file_name = f"{position:02d}-{_section_slug(title)}.md"
            file_path = os.path.join(bundle_dir, file_name)
            with open(file_path, "w", encoding="utf-8") as handle:
                handle.write(text)
            os.chmod(file_path, 0o444)
            names.append(f"bundle/{file_name}")
        os.chmod(bundle_dir, 0o555)

        sandbox = _Sandbox(root, module, runner)
        tool_endpoint = _load(base, "llm-tool-endpoint", "llm_tool_endpoint")
        outcome = tool_endpoint.run_tool_loop(
            _system_text(module, _declared_assets(base, slug)),
            _prompt_text(names),
            model,
            _tools(),
            sandbox.execute,
            max_turns=max_turns,
            max_tool_calls=max_tool_calls,
            wall_seconds=wall_seconds,
            repo_root=repo_root,
            claude_command=claude_command,
        )

        transcript = _get(outcome, "transcript", [])
        digest = hashlib.sha256(
            json.dumps(transcript, sort_keys=True, default=str).encode("utf-8")).hexdigest()
        common = {
            "turns": _get(outcome, "turns", 0),
            "tool_calls": _get(outcome, "tool_calls", 0),
            "isolation": level,
            "transcript_sha256": "sha256:" + digest,
        }

        if not sandbox.finished:
            stop = _get(outcome, "stop")
            if stop == "error":
                error = _get(outcome, "model_call_error")
            elif stop == "budget_exhausted":
                error = {"category": "agent_budget_exhausted",
                         "message": f"agent stopped without calling finish: {stop}"}
            else:
                error = {"category": "agent_unfinished",
                         "message": f"agent stopped without calling finish: {stop}"}
            return make_result(model_call_error=error, **common)

        work_dir = os.path.join(root, "work")
        candidate = {}
        for dirpath, _, files in os.walk(work_dir):
            for file_name in files:
                full = os.path.join(dirpath, file_name)
                if not os.path.isfile(full) or os.path.islink(full):
                    continue
                rel = os.path.relpath(full, work_dir).replace(os.sep, "/")
                with open(full, "rb") as handle:
                    data = handle.read()
                try:
                    candidate[rel] = data.decode("utf-8")
                except UnicodeDecodeError:
                    return make_result(model_call_error={
                        "category": "undecodable_file",
                        "message": f"work/{rel} is not valid UTF-8",
                    }, **common)
        if f"{module}.py" not in candidate and f"{module}/__init__.py" not in candidate:
            return make_result(model_call_error={
                "category": "missing_module",
                "message": f"work/ holds neither {module}.py nor {module}/__init__.py",
            }, **common)
        category, messages = generator.check_assets(component_id, candidate,
                                                    repo_root=repo_root)
        if category is not None:
            return make_result(model_call_error={"category": category,
                                                 "message": "\n".join(messages)}, **common)
        if bundle["hint_code"] is None:
            generator.write_files(component_id, candidate, repo_root=repo_root)
        return make_result(files=candidate, **common)
    finally:
        runner.cleanup()
        if os.path.isdir(bundle_dir):
            os.chmod(bundle_dir, 0o755)
        shutil.rmtree(root, ignore_errors=True)
