"""Agentic generation: the model works through tools in a sandbox holding
only its spec bundle, writing and running its own code and tests, until it
calls ``finish``. Returns ``generator``'s ``GenerationResult``.
"""

import hashlib
import importlib.util
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path

AGENT_PROMPT_VERSION = "agent-v2"
CONTAINER_ENGINES = ("podman", "docker")

_MAX_RESULT_CHARS = 8192
_MAX_FILE_BYTES = 524288
_MAX_FILES = 200
_RUN_SECONDS = 60
_ENGINE_SECONDS = 30
_ENGINE_MINIMUMS = {"podman": (4, 0), "docker": (24, 0)}
_NO_ENGINE = "no container engine available: code is not run"
_REFUSAL = (
    "not run while test runs are not contained: {}; a test that must signal "
    "such a PID needs a box (sandbox-exec, unshare or bwrap), or must hold the "
    "call only as text it never runs"
)
_VERSIONS_SCRIPT = (
    "import sys, pytest; print('%d.%d' % sys.version_info[:2]); "
    "print(pytest.__version__)"
)
_SCRATCH_TESTS = ["-m", "pytest", "-q", "-p", "no:cacheprovider", "--noconftest", "scratch"]

_TOOLS = (
    ("list_files",
     "List every file at any depth under a directory, one path relative to "
     "the sandbox root per line, sorted.",
     ("path",)),
    ("read_file",
     "Read a file; its path is relative to the sandbox root, e.g. bundle/01-spec.md.",
     ("path",)),
    ("write_file",
     "Write content to a file under work/ or scratch/, making parent directories.",
     ("path", "content")),
    ("delete_file",
     "Delete a file under work/ or scratch/.",
     ("path",)),
    ("check_import",
     "Import the component's module with work/ on the import path; returns "
     "the exit code and output.",
     ()),
    ("run_scratch_tests",
     "Run pytest over scratch/ with work/ on the import path; returns the "
     "exit code and output.",
     ()),
    ("finish",
     "Call when work/ holds the finished component, with a short summary.",
     ("summary",)),
)
_TOOL_ARGS = {name: args for name, _, args in _TOOLS}


def _get(obj, key):
    if isinstance(obj, dict):
        return obj.get(key)
    return getattr(obj, key, None)


def _tool_root():
    here = Path(__file__).resolve()
    for parent in here.parents:
        if parent.name == "gen":
            return parent.parent
    return here.parents[1]


def _load_path(path, label):
    name = "_hotdocs_agentic_%s_%s" % (label, uuid.uuid4().hex)
    spec = importlib.util.spec_from_file_location(name, str(path))
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _load_dependency(root_path, slug, module_name):
    directory = root_path / "gen" / slug
    if not directory.is_dir():
        directory = _tool_root() / "gen" / slug
    return _load_path(directory / (module_name + ".py"), module_name)


def _engine_run(args, timeout):
    try:
        done = subprocess.run(args, capture_output=True, text=True,
                              errors="replace", timeout=timeout)
    except (subprocess.TimeoutExpired, OSError):
        return -1, "", ""
    return done.returncode, done.stdout, done.stderr


def _last_line(err, out):
    for text in (err, out):
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        if lines:
            return lines[-1]
    return ""


def _find_engine():
    """The first usable engine as ``(found path, kind)``, or None."""
    for name in CONTAINER_ENGINES:
        found = shutil.which(name)
        if found is None:
            continue
        code, out, _ = _engine_run([found, "--version"], _ENGINE_SECONDS)
        words = out.split()
        match = re.search(r"[0-9]+(\.[0-9]+)+", out)
        if code != 0 or not words or match is None:
            continue
        kind = words[0].lower()
        if kind not in _ENGINE_MINIMUMS:
            continue
        version = tuple(int(n) for n in match.group(0).split(".")[:2])
        if version < _ENGINE_MINIMUMS[kind]:
            continue
        code, _, _ = _engine_run([found, "info"], _ENGINE_SECONDS)
        if code != 0:
            return None
        return found, kind
    return None


def _python_interpreter(root_path):
    adapter = _load_dependency(root_path, "kind-python", "kind_python")
    return _get(adapter.provision(root_path), "interpreter")


def _make_image(engine_path, python, root_path):
    """Return ``(tag, failure message or None)``."""
    printed = subprocess.run([python, "-I", "-c", _VERSIONS_SCRIPT],
                             capture_output=True, text=True).stdout.split()
    text = ("FROM docker.io/library/python:%s-slim\n"
            "RUN pip install --no-cache-dir pytest==%s\n" % (printed[0], printed[1]))
    lock = root_path / "environments" / "python" / "requirements.lock"
    has_lock = lock.is_file()
    lock_bytes = b""
    if has_lock:
        lock_bytes = lock.read_bytes()
        text += ("COPY requirements.lock /tmp/requirements.lock\n"
                 "RUN pip install --no-cache-dir -r /tmp/requirements.lock\n")
    digest = hashlib.sha256(text.encode("utf-8") + lock_bytes).hexdigest()
    tag = "localhost/hotdocs-agent:" + digest[:12]
    code, _, _ = _engine_run([engine_path, "image", "inspect", tag], _ENGINE_SECONDS)
    if code == 0:
        return tag, None
    directory = tempfile.mkdtemp()
    try:
        Path(directory, "Containerfile").write_text(text, encoding="utf-8")
        if has_lock:
            Path(directory, "requirements.lock").write_bytes(lock_bytes)
        code, out, err = _engine_run(
            [engine_path, "build", "--tag", tag, "--file",
             directory + "/Containerfile", directory], None)
        if code != 0:
            return tag, "agentic sandbox: image build failed: " + _last_line(err, out)
        return tag, None
    finally:
        shutil.rmtree(directory, ignore_errors=True)


def _policy_options():
    text = (Path(__file__).parent / "sandbox" / "policy.txt").read_text(encoding="utf-8")
    options = []
    for line in text.splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            options.append(line)
    return options


def _limit_child():
    import resource
    resource.setrlimit(resource.RLIMIT_CPU, (_RUN_SECONDS, _RUN_SECONDS))
    resource.setrlimit(resource.RLIMIT_NOFILE, (256, 256))


def _bundle_file_name(position, title):
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    return "%02d-%s.md" % (position, slug)


def _declared_assets(root_path, slug):
    component_md = root_path / "specs" / "components" / slug / "component.md"
    if not component_md.is_file():
        return []
    paths = []
    for line in component_md.read_text(encoding="utf-8").splitlines()[1:]:
        if line.strip() == "---":
            break
        if line.startswith("assets:"):
            inner = line[line.index("[") + 1:line.rindex("]")]
            for item in inner.split(","):
                item = item.strip()
                if item:
                    paths.append(item.partition(":")[2].strip())
    return paths


def _system_text(module, assets):
    asset_text = ""
    if assets:
        asset_text = (", plus each asset the component declares, at its path under "
                      "work/: " + ", ".join("`work/%s`" % p for p in assets))
    return (
        "You are writing one component's code inside a sandbox directory, the "
        "root every tool path is relative to (written with `/`). It holds "
        "exactly four directories:\n"
        "- `bundle/`: your spec bundle, read-only.\n"
        "- `work/`: the only output. It must hold `%s.py` or `%s/__init__.py`%s, "
        "and no other non-`.py` file.\n"
        "- `scratch/`: your own tests, run with `run_scratch_tests`. It is "
        "discarded at the end and never kept.\n"
        "- `tmp/`: temporary files; the runs' HOME and TMPDIR.\n"
        "You have no other access: nothing outside these directories is "
        "reachable, and code you run has no network.\n"
        "When you are done, call the tool `finish`.\n" % (module, module, asset_text)
    )


def _prompt_text(names):
    listing = "\n".join("bundle/" + name for name in names)
    return (
        "Your spec bundle is these files, in order:\n%s\n\n"
        "Read them all with `read_file` before writing anything. Then write the "
        "component under `work/`, check it with `check_import`, write tests "
        "under `scratch/` and run them with `run_scratch_tests`, revise until "
        "they pass, and call `finish`.\n" % listing
    )


def _tool_specs():
    return [
        {"name": name,
         "description": description,
         "input_schema": {
             "type": "object",
             "properties": {arg: {"type": "string"} for arg in args},
             "required": list(args),
         }}
        for name, description, args in _TOOLS
    ]


class _Sandbox:
    def __init__(self, root, module, engine, tag, python, allow_unisolated,
                 run_env, containment):
        self.root = root
        self.module = module
        self.engine = engine
        self.tag = tag
        self.python = python
        self.allow_unisolated = allow_unisolated
        self.run_env = run_env
        self.containment = containment
        self.finished = False
        self.live = set()

    def populate(self, sections):
        for directory in ("bundle", "work", "scratch", "tmp"):
            os.mkdir(os.path.join(self.root, directory))
        names = []
        bundle_dir = os.path.join(self.root, "bundle")
        for position, (title, text) in enumerate(sections, start=1):
            name = _bundle_file_name(position, title)
            path = os.path.join(bundle_dir, name)
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(text)
            os.chmod(path, 0o444)
            names.append(name)
        os.chmod(bundle_dir, 0o555)
        return names

    def close(self):
        for name in list(self.live):
            _engine_run([self.engine[0], "rm", "--force", name], _ENGINE_SECONDS)
        self.live.clear()
        bundle_dir = os.path.join(self.root, "bundle")
        if os.path.isdir(bundle_dir):
            os.chmod(bundle_dir, 0o755)
        shutil.rmtree(self.root, ignore_errors=True)

    # -- tools -------------------------------------------------------------

    def execute(self, name, arguments):
        text, is_error = self._call(name, arguments)
        if len(text) > _MAX_RESULT_CHARS:
            text = text[:_MAX_RESULT_CHARS] + "\n[truncated]"
        return text, is_error

    def _call(self, name, arguments):
        if self.finished:
            return "already finished", True
        if name not in _TOOL_ARGS:
            return "bad call: unknown tool %s" % (name,), True
        for arg in _TOOL_ARGS[name]:
            if not isinstance(arguments.get(arg), str):
                return "bad call: missing %s" % arg, True
        full = None
        if "path" in _TOOL_ARGS[name]:
            full = self._resolve(arguments["path"], name in ("write_file", "delete_file"))
            if full is None:
                return "path not allowed: %s" % arguments["path"], True
        try:
            return getattr(self, "_tool_" + name)(arguments, full)
        except OSError as exc:
            return "%s failed: %s" % (name, exc), True

    def _resolve(self, path, write):
        allowed = ("work", "scratch") if write else ("bundle", "work", "scratch")
        if not path or os.path.isabs(path):
            return None
        parts = path.split("/")
        if ".." in parts or parts[0] not in allowed:
            return None
        current = self.root
        for part in parts:
            current = os.path.join(current, part)
            if os.path.islink(current):
                return None
        full = os.path.join(self.root, path)
        real = os.path.realpath(full)
        if real != self.root and not real.startswith(self.root + os.sep):
            return None
        return full

    def _relative(self, path):
        return os.path.relpath(path, self.root).replace(os.sep, "/")

    def _tool_list_files(self, arguments, full):
        if not os.path.isdir(full):
            return "not found: %s" % arguments["path"], True
        names = []
        for dirpath, _, filenames in os.walk(full):
            for filename in filenames:
                names.append(self._relative(os.path.join(dirpath, filename)))
        return "\n".join(sorted(names)), False

    def _tool_read_file(self, arguments, full):
        if not os.path.isfile(full):
            return "not found: %s" % arguments["path"], True
        with open(full, "rb") as handle:
            return handle.read().decode("utf-8", errors="replace"), False

    def _file_count(self):
        count = 0
        for directory in ("work", "scratch"):
            for _, _, filenames in os.walk(os.path.join(self.root, directory)):
                count += len(filenames)
        return count

    def _tool_write_file(self, arguments, full):
        path = arguments["path"]
        data = arguments["content"].encode("utf-8")
        if len(data) > _MAX_FILE_BYTES:
            return ("too large: %s is %d bytes, limit %d"
                    % (path, len(data), _MAX_FILE_BYTES)), True
        if not os.path.lexists(full) and self._file_count() >= _MAX_FILES:
            return "too many files: limit %d" % _MAX_FILES, True
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "wb") as handle:
            handle.write(data)
        return "wrote %s" % path, False

    def _tool_delete_file(self, arguments, full):
        if not os.path.isfile(full):
            return "not found: %s" % arguments["path"], True
        os.remove(full)
        return "deleted %s" % arguments["path"], False

    def _tool_check_import(self, arguments, full):
        return self._run_code(["-c", "import %s" % self.module])

    def _tool_run_scratch_tests(self, arguments, full):
        return self._run_code(list(_SCRATCH_TESTS))

    def _tool_finish(self, arguments, full):
        self.finished = True
        return "finished", False

    # -- running code ------------------------------------------------------

    def _run_code(self, tail):
        if self.engine is not None:
            return self._run_container(tail)
        if not self.allow_unisolated:
            return _NO_ENGINE, True
        return self._run_host(tail)

    def _run_container(self, tail):
        engine_path, kind = self.engine
        name = "hotdocs-" + secrets.token_hex(6)
        if kind == "podman":
            user = "--userns=keep-id"
        else:
            user = "--user=%d:%d" % (os.getuid(), os.getgid())
        root = self.root
        args = [engine_path, "run", "--rm", "--name", name, "--pull=never"]
        args += _policy_options()
        args += [
            user,
            "--volume=%s/bundle:/sandbox/bundle:ro" % root,
            "--volume=%s/work:/sandbox/work" % root,
            "--volume=%s/scratch:/sandbox/scratch" % root,
            "--volume=%s/tmp:/sandbox/tmp" % root,
            "--workdir=/sandbox",
            "--env=HOME=/sandbox/tmp",
            "--env=TMPDIR=/sandbox/tmp",
            "--env=PYTHONPATH=/sandbox/work",
            "--env=PYTHONDONTWRITEBYTECODE=1",
            self.tag,
            "python",
        ]
        args += tail
        self.live.add(name)
        proc = subprocess.Popen(args, stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        try:
            out, _ = proc.communicate(timeout=_RUN_SECONDS)
        except subprocess.TimeoutExpired:
            _engine_run([engine_path, "rm", "--force", name], _ENGINE_SECONDS)
            self.live.discard(name)
            proc.kill()
            out, _ = proc.communicate()
            return "timeout\n" + out.decode("utf-8", errors="replace"), False
        self.live.discard(name)
        return "%d\n%s" % (proc.returncode, out.decode("utf-8", errors="replace")), False

    def _run_host(self, tail):
        contained = _get(self.containment, "contained")
        work = os.path.join(self.root, "work")
        if not contained:
            sources = []
            for dirpath, _, filenames in os.walk(work):
                for filename in filenames:
                    if filename.endswith(".py"):
                        sources.append(Path(dirpath, filename).resolve())
            findings = self.run_env.unsafe_signals(sorted(sources))
            if findings:
                return _REFUSAL.format(findings[0]), True
        prefix = _get(self.containment, "prefix")
        prefix = list(prefix() if callable(prefix) else prefix or [])
        tmp = os.path.join(self.root, "tmp")
        env = {
            "PATH": "/usr/bin:/bin",
            "HOME": tmp,
            "TMPDIR": tmp,
            "PYTHONPATH": work,
            "PYTHONDONTWRITEBYTECODE": "1",
            "HOTDOCS_CONTAINED": "1",
        }
        proc = subprocess.Popen(prefix + [self.python] + tail, cwd=self.root, env=env,
                                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, preexec_fn=_limit_child)
        try:
            out, _ = proc.communicate(timeout=_RUN_SECONDS)
        except subprocess.TimeoutExpired:
            self.run_env.kill_tree(proc.pid)
            out, _ = proc.communicate()
            return "timeout\n" + out.decode("utf-8", errors="replace"), False
        return "%d\n%s" % (proc.returncode, out.decode("utf-8", errors="replace")), False

    # -- the candidate -----------------------------------------------------

    def candidate(self):
        """Return ``(files, model_call_error or None)``."""
        work = os.path.join(self.root, "work")
        files = {}
        for dirpath, _, filenames in os.walk(work):
            for filename in filenames:
                path = os.path.join(dirpath, filename)
                relative = os.path.relpath(path, work).replace(os.sep, "/")
                with open(path, "rb") as handle:
                    data = handle.read()
                try:
                    files[relative] = data.decode("utf-8")
                except UnicodeDecodeError:
                    return {}, {"category": "undecodable_file",
                                "message": "work/%s is not valid UTF-8" % relative}
        return dict(sorted(files.items())), None


def generate_agentic(bundle, model, retry_feedback=None, *, repo_root=None,
                     allow_unisolated_exec=False, max_turns=40, max_tool_calls=120,
                     wall_seconds=1800.0, claude_command="claude"):
    root_path = Path(repo_root) if repo_root is not None else Path.cwd()
    generator = _load_dependency(root_path, "generator", "generator")
    component_id = bundle["component_id"]

    def result(**fields):
        values = {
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
        values.update(fields)
        return generator.GenerationResult(**values)

    reason = generator.check_write_allowed(bundle, repo_root)
    if reason:
        return result(refused=reason)
    category, messages = generator.check_asset_environment(component_id, repo_root)
    if category:
        return result(model_call_error={"category": category,
                                        "message": "\n".join(messages)})

    slug = component_id.removeprefix("comp-")
    module = slug.replace("-", "_")
    tool_endpoint = _load_dependency(root_path, "llm-tool-endpoint", "llm_tool_endpoint")

    engine = _find_engine()
    python = None
    tag = None
    run_env = None
    containment = None
    if engine is not None or allow_unisolated_exec:
        python = _python_interpreter(root_path)
    if engine is not None:
        isolation = engine[1]
        tag, failure = _make_image(engine[0], python, root_path)
        if failure is not None:
            return result(model_call_error={"category": "environment",
                                            "message": failure})
    elif allow_unisolated_exec:
        isolation = "unisolated"
        run_env = _load_path(_tool_root() / "gen" / "run-environment" / "run_environment.py",
                             "run_environment")
        containment = run_env.containment()
    else:
        isolation = "none"

    sections = generator.render_prompt_sections(bundle, retry_feedback)
    root = os.path.realpath(tempfile.mkdtemp(prefix="hotdocs-agent-"))
    sandbox = _Sandbox(root, module, engine, tag, python, allow_unisolated_exec,
                       run_env, containment)
    try:
        names = sandbox.populate(sections)
        system = _system_text(module, _declared_assets(root_path, slug))
        prompt = _prompt_text(names)
        loop = tool_endpoint.run_tool_loop(
            system, prompt, model, _tool_specs(), sandbox.execute,
            max_turns=max_turns, max_tool_calls=max_tool_calls,
            wall_seconds=wall_seconds, repo_root=repo_root,
            claude_command=claude_command)
        transcript = _get(loop, "transcript")
        digest = hashlib.sha256(
            json.dumps(transcript, sort_keys=True, default=str).encode("utf-8")).hexdigest()
        common = {
            "turns": _get(loop, "turns"),
            "tool_calls": _get(loop, "tool_calls"),
            "isolation": isolation,
            "transcript_sha256": "sha256:" + digest,
        }
        if not sandbox.finished:
            stop = _get(loop, "stop")
            if stop == "error":
                error = _get(loop, "model_call_error")
            elif stop == "budget_exhausted":
                error = {"category": "agent_budget_exhausted",
                         "message": "agent stopped before calling finish: %s" % stop}
            else:
                error = {"category": "agent_unfinished",
                         "message": "agent stopped before calling finish: %s" % stop}
            return result(model_call_error=error, **common)

        files, error = sandbox.candidate()
        if error is None and "%s.py" % module not in files \
                and "%s/__init__.py" % module not in files:
            error = {"category": "missing_module",
                     "message": "work/ holds neither %s.py nor %s/__init__.py"
                                % (module, module)}
        if error is None:
            category, messages = generator.check_assets(component_id, files,
                                                        repo_root=repo_root)
            if category:
                error = {"category": category, "message": "\n".join(messages)}
        if error is not None:
            return result(model_call_error=error, **common)
        if bundle["hint_code"] is None:
            generator.write_files(component_id, files, repo_root=repo_root)
        return result(files=files, **common)
    finally:
        sandbox.close()
