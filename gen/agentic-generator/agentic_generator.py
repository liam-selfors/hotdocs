"""Agentic generation: the model writes a component's code through tools,
inside a sandbox holding only its spec bundle, until it calls `finish`."""

import hashlib
import importlib.util
import json
import os
import re
import resource
import secrets
import shutil
import stat
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path

AGENT_PROMPT_VERSION = "agent-v2"
CONTAINER_ENGINES = ("podman", "docker")

_CUT = 8192
_MAX_BYTES = 524288
_MAX_FILES = 200
_RUN_SECONDS = 60
_MINIMUM = {"podman": (4, 0), "docker": (24, 0)}

_TOOL_ARGS = {
    "list_files": ("path",),
    "read_file": ("path",),
    "write_file": ("path", "content"),
    "delete_file": ("path",),
    "check_import": (),
    "run_scratch_tests": (),
    "finish": ("summary",),
}
_DESCRIPTIONS = {
    "list_files": "List every file at any depth under the directory `path`, one path per line, relative to the sandbox root.",
    "read_file": "Read the file at `path` as UTF-8 text.",
    "write_file": "Write `content` to the file at `path` under work/ or scratch/, making parent directories.",
    "delete_file": "Delete the file at `path` under work/ or scratch/.",
    "check_import": "Import the module from work/ and report the exit code and output.",
    "run_scratch_tests": "Run pytest over scratch/ and report the exit code and output.",
    "finish": "Call when work/ holds the finished component; `summary` says what you wrote.",
}
_WRITE_TOOLS = ("write_file", "delete_file")
_PYTEST = ["-m", "pytest", "-q", "-p", "no:cacheprovider", "--noconftest", "scratch"]
_VERSIONS = (
    "import sys, pytest; print('%d.%d' % sys.version_info[:2]); "
    "print(pytest.__version__)"
)
_REFUSAL = (
    "not run while test runs are not contained: {}; a test that must signal "
    "such a PID needs a box (sandbox-exec, unshare or bwrap), or must hold the "
    "call only as text it never runs"
)


def _get(obj, key, default=None):
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def _tool_root():
    here = Path(os.path.abspath(__file__))
    for parent in here.parents:
        if parent.name == "gen":
            return parent.parent
    return here.parent


def _load_dependency(repo_root, slug, module):
    directory = Path(repo_root) / "gen" / slug
    if not directory.is_dir():
        directory = _tool_root() / "gen" / slug
    name = f"_agentic_generator_{module}_{uuid.uuid4().hex}"
    spec = importlib.util.spec_from_file_location(name, directory / f"{module}.py")
    loaded = importlib.util.module_from_spec(spec)
    sys.modules[name] = loaded
    spec.loader.exec_module(loaded)
    return loaded


def _cut(text):
    if len(text) > _CUT:
        return text[:_CUT] + "\n[truncated]"
    return text


def _quiet(args):
    try:
        return subprocess.run(args, capture_output=True, text=True,
                              errors="replace", timeout=30)
    except subprocess.TimeoutExpired:
        return None


def _find_engine():
    for name in CONTAINER_ENGINES:
        found = shutil.which(name)
        if found is None:
            continue
        version = _quiet([found, "--version"])
        if version is None or version.returncode != 0:
            continue
        words = version.stdout.split()
        kind = words[0].lower() if words else ""
        match = re.search(r"[0-9]+(\.[0-9]+)+", version.stdout)
        if kind not in _MINIMUM or match is None:
            continue
        if tuple(int(n) for n in match.group(0).split(".")[:2]) < _MINIMUM[kind]:
            continue
        info = _quiet([found, "info"])
        if info is None or info.returncode != 0:
            continue
        return found, kind
    return None, None


def _interpreter(repo_root):
    adapter = _load_dependency(repo_root, "kind-python", "kind_python")
    return _get(adapter.provision(repo_root), "interpreter")


def _make_image(engine, python, repo_root):
    probe = subprocess.run([python, "-I", "-c", _VERSIONS], capture_output=True,
                           text=True, errors="replace")
    major_minor, pytest_version = probe.stdout.split()[:2]
    text = (f"FROM docker.io/library/python:{major_minor}-slim\n"
            f"RUN pip install --no-cache-dir pytest=={pytest_version}\n")
    lock = Path(repo_root) / "environments" / "python" / "requirements.lock"
    has_lock = lock.is_file()
    lock_bytes = b""
    if has_lock:
        lock_bytes = lock.read_bytes()
        text += ("COPY requirements.lock /tmp/requirements.lock\n"
                 "RUN pip install --no-cache-dir -r /tmp/requirements.lock\n")
    digest = hashlib.sha256(text.encode("utf-8") + lock_bytes).hexdigest()
    tag = "localhost/hotdocs-agent:" + digest[:12]
    inspect = subprocess.run([engine, "image", "inspect", tag], capture_output=True)
    if inspect.returncode == 0:
        return tag, None
    build_dir = tempfile.mkdtemp()
    try:
        Path(build_dir, "Containerfile").write_bytes(text.encode("utf-8"))
        if has_lock:
            Path(build_dir, "requirements.lock").write_bytes(lock_bytes)
        built = subprocess.run(
            [engine, "build", "--tag", tag, "--file",
             f"{build_dir}/Containerfile", build_dir],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, errors="replace")
    finally:
        shutil.rmtree(build_dir, ignore_errors=True)
    if built.returncode != 0:
        lines = [line.strip() for line in built.stdout.splitlines() if line.strip()]
        last = lines[-1] if lines else ""
        return tag, f"agentic sandbox: image build failed: {last}"
    return tag, None


def _declared_assets(repo_root, slug):
    component = Path(repo_root) / "specs" / "components" / slug / "component.md"
    if not component.is_file():
        return []
    lines = component.read_text(encoding="utf-8").splitlines()
    frontmatter = []
    if lines and lines[0].strip() == "---":
        for line in lines[1:]:
            if line.strip() == "---":
                break
            frontmatter.append(line)
    for line in frontmatter:
        if line.startswith("assets:"):
            start = line.find("[")
            end = line.find("]", start + 1)
            items = [item.strip() for item in line[start + 1:end].split(",")]
            return [item.split(":", 1)[1].strip() for item in items if item]
    return []


def _build_sandbox(root, sections):
    for directory in ("bundle", "work", "scratch", "tmp"):
        os.mkdir(os.path.join(root, directory))
    names = []
    for position, (title, text) in enumerate(sections, 1):
        slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
        name = f"bundle/{position:02d}-{slug}.md"
        target = os.path.join(root, name)
        with open(target, "wb") as handle:
            handle.write(text.encode("utf-8"))
        os.chmod(target, 0o444)
        names.append(name)
    os.chmod(os.path.join(root, "bundle"), 0o555)
    return names


def _remove_sandbox(root):
    for dirpath, _dirnames, _filenames in os.walk(root):
        try:
            os.chmod(dirpath, 0o700)
        except OSError:
            pass
    shutil.rmtree(root, ignore_errors=True)


def _system_text(component_id, module, assets):
    if assets:
        asset_text = (", plus each of these asset files: "
                      + ", ".join(f"work/{path}" for path in assets))
    else:
        asset_text = ""
    return (
        f"You are writing the code of the component {component_id} inside a sandbox.\n"
        "The sandbox is one directory holding exactly four directories:\n"
        "- bundle/: the component's spec bundle, read-only, one file per section.\n"
        f"- work/: your only output. When you finish it must hold {module}.py or "
        f"{module}/__init__.py{asset_text}, and no other non-.py file.\n"
        "- scratch/: your own tests, run by run_scratch_tests. It is discarded "
        "when you finish.\n"
        "- tmp/: the HOME and TMPDIR of the code you run.\n"
        "You have no other access: no network, no repository and nothing outside "
        "these directories. Every path you give a tool is relative to the sandbox, "
        f"written with /, such as bundle/01-spec.md or work/{module}.py.\n"
        f"check_import runs `import {module}` with work/ on the import path; "
        "run_scratch_tests runs pytest over scratch/.\n"
        "When you are done, call the tool finish."
    )


def _prompt_text(component_id, names):
    listing = "\n".join(names)
    return (
        f"Generate the component {component_id}. Its spec bundle is these files, "
        f"in order:\n{listing}\n\n"
        "Read them all with read_file before writing anything. Then write the "
        "component in work/, test it with your own tests in scratch/, revise "
        "until it works, and call finish."
    )


def _tools():
    return [
        {
            "name": name,
            "description": _DESCRIPTIONS[name],
            "input_schema": {
                "type": "object",
                "properties": {arg: {"type": "string"} for arg in args},
                "required": list(args),
            },
        }
        for name, args in _TOOL_ARGS.items()
    ]


def _policy_options():
    policy = Path(os.path.dirname(os.path.abspath(__file__))) / "sandbox" / "policy.txt"
    lines = [line.strip() for line in policy.read_text(encoding="utf-8").splitlines()]
    return [line for line in lines if line and not line.startswith("#")]


def _child_limits():
    resource.setrlimit(resource.RLIMIT_CPU, (_RUN_SECONDS, _RUN_SECONDS))
    resource.setrlimit(resource.RLIMIT_NOFILE, (256, 256))


class _Sandbox:
    def __init__(self, root, module, engine, kind, image, python, allow,
                 contained, prefix, run_env):
        self.root = root
        self.module = module
        self.engine = engine
        self.kind = kind
        self.image = image
        self.python = python
        self.allow = allow
        self.contained = contained
        self.prefix = prefix
        self.run_env = run_env
        self.finished = False

    def execute(self, name, arguments):
        try:
            text, error = self._execute(name, arguments)
        except Exception as exc:
            text, error = f"{name} failed: {exc}", True
        return _cut(text), error

    def _execute(self, name, arguments):
        if self.finished:
            return "already finished", True
        if name not in _TOOL_ARGS:
            return f"bad call: unknown tool {name}", True
        for arg in _TOOL_ARGS[name]:
            if not isinstance(arguments, dict) or not isinstance(arguments.get(arg), str):
                return f"bad call: missing {arg}", True
        if "path" in _TOOL_ARGS[name]:
            path = arguments["path"]
            target = self._resolve(path, name in _WRITE_TOOLS)
            if target is None:
                return f"path not allowed: {path}", True
            return getattr(self, "_" + name)(path, target, arguments)
        if name == "finish":
            self.finished = True
            return "finished", False
        if name == "check_import":
            return self._run(["-c", f"import {self.module}"])
        return self._run(_PYTEST)

    def _resolve(self, path, writing):
        if not path or path.startswith("/") or os.path.isabs(path):
            return None
        parts = path.split("/")
        if ".." in parts:
            return None
        allowed = ("work", "scratch") if writing else ("bundle", "work", "scratch")
        if parts[0] not in allowed:
            return None
        current = self.root
        for part in parts:
            current = os.path.join(current, part)
            if os.path.islink(current):
                return None
        target = os.path.join(self.root, path)
        real = os.path.realpath(target)
        if real != self.root and not real.startswith(self.root + os.sep):
            return None
        return target

    def _list_files(self, path, target, arguments):
        if not os.path.isdir(target):
            return f"not found: {path}", True
        found = []
        for dirpath, _dirnames, filenames in os.walk(target):
            for filename in filenames:
                full = os.path.join(dirpath, filename)
                found.append(os.path.relpath(full, self.root).replace(os.sep, "/"))
        return "\n".join(sorted(found)), False

    def _read_file(self, path, target, arguments):
        if not os.path.isfile(target):
            return f"not found: {path}", True
        with open(target, "rb") as handle:
            return handle.read().decode("utf-8", "replace"), False

    def _write_file(self, path, target, arguments):
        data = arguments["content"].encode("utf-8")
        if len(data) > _MAX_BYTES:
            return f"too large: {path} is {len(data)} bytes, limit {_MAX_BYTES}", True
        if not os.path.lexists(target) and self._file_count() >= _MAX_FILES:
            return f"too many files: limit {_MAX_FILES}", True
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target, "wb") as handle:
            handle.write(data)
        return f"wrote {path}", False

    def _delete_file(self, path, target, arguments):
        if not os.path.isfile(target):
            return f"not found: {path}", True
        os.remove(target)
        return f"deleted {path}", False

    def _file_count(self):
        count = 0
        for directory in ("work", "scratch"):
            for _dirpath, _dirnames, filenames in os.walk(os.path.join(self.root, directory)):
                count += len(filenames)
        return count

    def _run(self, arguments):
        if self.engine is not None:
            return self._run_container(arguments)
        if not self.allow:
            return "no container engine available: code is not run", True
        return self._run_host(arguments)

    def _run_container(self, arguments):
        name = "hotdocs-" + secrets.token_hex(6)
        if self.kind == "podman":
            user = "--userns=keep-id"
        else:
            user = f"--user={os.getuid()}:{os.getgid()}"
        command = (
            [self.engine, "run", "--rm", "--name", name, "--pull=never"]
            + _policy_options()
            + [
                user,
                f"--volume={self.root}/bundle:/sandbox/bundle:ro",
                f"--volume={self.root}/work:/sandbox/work",
                f"--volume={self.root}/scratch:/sandbox/scratch",
                f"--volume={self.root}/tmp:/sandbox/tmp",
                "--workdir=/sandbox",
                "--env=HOME=/sandbox/tmp",
                "--env=TMPDIR=/sandbox/tmp",
                "--env=PYTHONPATH=/sandbox/work",
                "--env=PYTHONDONTWRITEBYTECODE=1",
                self.image,
                "python",
            ]
            + arguments
        )
        with tempfile.TemporaryFile() as output:
            process = subprocess.Popen(command, stdin=subprocess.DEVNULL,
                                       stdout=output, stderr=subprocess.STDOUT,
                                       start_new_session=True)
            timed_out = False
            try:
                try:
                    process.wait(timeout=_RUN_SECONDS)
                except subprocess.TimeoutExpired:
                    timed_out = True
            finally:
                subprocess.run([self.engine, "rm", "--force", name],
                               stdin=subprocess.DEVNULL, capture_output=True)
                if process.poll() is None:
                    process.kill()
            process.wait()
            output.seek(0)
            text = output.read().decode("utf-8", "replace")
        if timed_out:
            return f"timeout\n{text}", False
        return f"{process.returncode}\n{text}", False

    def _run_host(self, arguments):
        if not self.contained:
            work = Path(self.root, "work")
            paths = sorted(path.resolve() for path in work.rglob("*.py"))
            findings = self.run_env.unsafe_signals(paths)
            if findings:
                return _REFUSAL.format(findings[0]), True
        environment = {
            "PATH": "/usr/bin:/bin",
            "HOME": f"{self.root}/tmp",
            "TMPDIR": f"{self.root}/tmp",
            "PYTHONPATH": f"{self.root}/work",
            "PYTHONDONTWRITEBYTECODE": "1",
            "HOTDOCS_CONTAINED": "1",
        }
        command = self.prefix + [self.python] + arguments
        with tempfile.TemporaryFile() as output:
            process = subprocess.Popen(command, stdin=subprocess.DEVNULL,
                                       stdout=output, stderr=subprocess.STDOUT,
                                       cwd=self.root, env=environment,
                                       preexec_fn=_child_limits,
                                       start_new_session=True)
            timed_out = False
            try:
                try:
                    process.wait(timeout=_RUN_SECONDS)
                except subprocess.TimeoutExpired:
                    timed_out = True
            finally:
                if process.poll() is None:
                    self.run_env.kill_tree(process.pid)
            process.wait()
            output.seek(0)
            text = output.read().decode("utf-8", "replace")
        if timed_out:
            return f"timeout\n{text}", False
        return f"{process.returncode}\n{text}", False


def _candidate(root, module):
    work = os.path.join(root, "work")
    files = {}
    for dirpath, _dirnames, filenames in os.walk(work):
        for filename in filenames:
            full = os.path.join(dirpath, filename)
            if not stat.S_ISREG(os.lstat(full).st_mode):
                continue
            relative = os.path.relpath(full, work).replace(os.sep, "/")
            with open(full, "rb") as handle:
                data = handle.read()
            try:
                files[relative] = data.decode("utf-8")
            except UnicodeDecodeError:
                return {}, {"category": "undecodable_file",
                            "message": f"work/{relative} is not UTF-8"}
    if f"{module}.py" not in files and f"{module}/__init__.py" not in files:
        return {}, {"category": "missing_module",
                    "message": f"work/ holds neither {module}.py nor {module}/__init__.py"}
    return dict(sorted(files.items())), None


def generate_agentic(bundle, model, retry_feedback=None, *, repo_root=None,
                     allow_unisolated_exec=False, max_turns=40, max_tool_calls=120,
                     wall_seconds=1800.0, claude_command="claude"):
    repo_root = Path(repo_root) if repo_root is not None else _tool_root()
    generator = _load_dependency(repo_root, "generator", "generator")
    component_id = bundle["component_id"]

    def result(**overrides):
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
        fields.update(overrides)
        return generator.GenerationResult(**fields)

    reason = generator.check_write_allowed(bundle, repo_root)
    if reason:
        return result(refused=reason)
    category, messages = generator.check_asset_environment(component_id, repo_root)
    if category is not None:
        return result(model_call_error={"category": category,
                                        "message": "\n".join(messages)})

    slug = component_id.removeprefix("comp-")
    module = slug.replace("-", "_")
    engine, kind = _find_engine()
    image = python = run_env = None
    contained = True
    prefix = []
    if engine is not None:
        isolation = kind
        python = _interpreter(repo_root)
        image, failure = _make_image(engine, python, repo_root)
        if failure is not None:
            return result(model_call_error={"category": "environment",
                                            "message": failure},
                          isolation=isolation)
    elif allow_unisolated_exec:
        isolation = "unisolated"
        python = _interpreter(repo_root)
        run_env = _load_dependency(repo_root, "run-environment", "run_environment")
        box = run_env.containment()
        contained = bool(_get(box, "contained"))
        box_prefix = _get(box, "prefix", [])
        prefix = list(box_prefix() if callable(box_prefix) else box_prefix)
    else:
        isolation = "none"

    root = os.path.realpath(tempfile.mkdtemp(prefix="hotdocs-agent-"))
    try:
        sections = generator.render_prompt_sections(bundle, retry_feedback)
        names = _build_sandbox(root, sections)
        system = _system_text(component_id, module, _declared_assets(repo_root, slug))
        prompt = _prompt_text(component_id, names)
        sandbox = _Sandbox(root, module, engine, kind, image, python,
                           allow_unisolated_exec, contained, prefix, run_env)
        endpoint = _load_dependency(repo_root, "llm-tool-endpoint", "llm_tool_endpoint")
        loop = endpoint.run_tool_loop(
            system, prompt, model, _tools(), sandbox.execute,
            max_turns=max_turns, max_tool_calls=max_tool_calls,
            wall_seconds=wall_seconds, repo_root=repo_root,
            claude_command=claude_command)
        stop = _get(loop, "stop")
        transcript = _get(loop, "transcript")
        digest = hashlib.sha256(
            json.dumps(transcript, sort_keys=True, default=str).encode("utf-8")
        ).hexdigest()
        common = {
            "turns": _get(loop, "turns"),
            "tool_calls": _get(loop, "tool_calls"),
            "isolation": isolation,
            "transcript_sha256": "sha256:" + digest,
        }
        if not sandbox.finished:
            if stop == "error":
                error = _get(loop, "model_call_error")
            elif stop == "budget_exhausted":
                error = {"category": "agent_budget_exhausted",
                         "message": f"agent stopped without calling finish: {stop}"}
            else:
                error = {"category": "agent_unfinished",
                         "message": f"agent stopped without calling finish: {stop}"}
            return result(model_call_error=error, **common)
        files, error = _candidate(root, module)
        if error is None:
            category, messages = generator.check_assets(component_id, files,
                                                        repo_root=repo_root)
            if category is not None:
                error = {"category": category, "message": "\n".join(messages)}
        if error is not None:
            return result(model_call_error=error, **common)
        if bundle["hint_code"] is None:
            generator.write_files(component_id, files, repo_root=repo_root)
        return result(files=files, **common)
    finally:
        _remove_sandbox(root)
