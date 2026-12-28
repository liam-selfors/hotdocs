"""Agentic generation: the model works through tools in a sandbox holding only
its spec bundle, writes and runs its own code and tests, and calls `finish`."""

import hashlib
import importlib.util
import json
import os
import re
import secrets
import shutil
import subprocess
import tempfile
from collections.abc import Mapping
from pathlib import Path

AGENT_PROMPT_VERSION = "agent-v2"
CONTAINER_ENGINES = ("podman", "docker")

_ENGINE_MINIMUMS = {"podman": (4, 0), "docker": (24, 0)}
_RESULT_LIMIT = 8192
_CONTENT_LIMIT = 524288
_FILE_LIMIT = 200
_RUN_SECONDS = 60
_NO_ENGINE = "no container engine available: code is not run"
_REFUSAL = (
    "not run while test runs are not contained: {finding}; a test that must "
    "signal such a PID needs a box (sandbox-exec, unshare or bwrap), or must "
    "hold the call only as text it never runs"
)

_TOOL_ARGS = {
    "list_files": ("path",),
    "read_file": ("path",),
    "write_file": ("path", "content"),
    "delete_file": ("path",),
    "check_import": (),
    "run_scratch_tests": (),
    "finish": ("summary",),
}

_TOOL_DESCRIPTIONS = {
    "list_files": "List every file at any depth under the directory `path` "
                  "(relative to the sandbox root, e.g. `bundle`), one path per line.",
    "read_file": "Read the file at `path` (relative to the sandbox root).",
    "write_file": "Write `content` to the file at `path` under work/ or scratch/, "
                  "making parent directories.",
    "delete_file": "Delete the file at `path` under work/ or scratch/.",
    "check_import": "Run `import <module>` with work/ on the Python path; returns "
                    "the exit code and output.",
    "run_scratch_tests": "Run pytest over scratch/ with work/ on the Python path; "
                         "returns the exit code and output.",
    "finish": "Call when the component in work/ is done, with a short `summary`.",
}


def _get(obj, key):
    if isinstance(obj, Mapping):
        return obj[key]
    return getattr(obj, key)


def _tool_root():
    for parent in Path(__file__).resolve().parents:
        if parent.name == "gen":
            return parent.parent
    return Path(__file__).resolve().parent


def _load(repo_root, slug, module):
    directory = Path(repo_root) / "gen" / slug
    if not directory.is_dir():
        directory = _tool_root() / "gen" / slug
    path = directory / f"{module}.py"
    name = "_hotdocs_agentic_{}_{}".format(
        module, hashlib.sha256(str(path).encode("utf-8")).hexdigest()[:12])
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    import sys
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def _slug_of(component_id):
    return component_id[len("comp-"):] if component_id.startswith("comp-") else component_id


def _section_slug(title):
    return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")


def _declared_assets(repo_root, slug):
    path = Path(repo_root) / "specs" / "components" / slug / "component.md"
    if not path.is_file():
        return []
    lines = path.read_text(encoding="utf-8").splitlines()
    if not lines or lines[0].strip() != "---":
        return []
    for line in lines[1:]:
        if line.strip() == "---":
            break
        if line.startswith("assets:"):
            inner = line[line.index("[") + 1:line.index("]")]
            return [item.strip().split(":", 1)[1].strip()
                    for item in inner.split(",") if item.strip()]
    return []


def _read_policy():
    text = (Path(__file__).parent / "sandbox" / "policy.txt").read_bytes().decode("utf-8")
    options = []
    for line in text.splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith("#"):
            options.append(stripped)
    return options


def _find_engine():
    for name in CONTAINER_ENGINES:
        found = shutil.which(name)
        if found is None:
            continue
        try:
            version = subprocess.run([found, "--version"], capture_output=True,
                                     text=True, timeout=30)
        except subprocess.TimeoutExpired:
            continue
        if version.returncode != 0:
            continue
        words = version.stdout.split()
        kind = words[0].lower() if words else ""
        match = re.search(r"[0-9]+(\.[0-9]+)+", version.stdout)
        if kind not in _ENGINE_MINIMUMS or match is None:
            continue
        numbers = tuple(int(x) for x in match.group(0).split(".")[:2])
        if numbers < _ENGINE_MINIMUMS[kind]:
            continue
        try:
            info = subprocess.run([found, "info"], capture_output=True, timeout=30)
        except subprocess.TimeoutExpired:
            return None
        if info.returncode != 0:
            return None
        return (found, kind)
    return None


def _provision_python(repo_root):
    adapter = _load(repo_root, "kind-python", "kind_python")
    return _get(adapter.provision(repo_root), "interpreter")


def _make_image(engine, python, repo_root):
    """Returns (tag, None) or (None, error message)."""
    probe = subprocess.run(
        [python, "-I", "-c",
         "import sys, pytest; print(str(sys.version_info[0]) + '.' + "
         "str(sys.version_info[1])); print(pytest.__version__)"],
        capture_output=True, text=True)
    major_minor, pytest_version = probe.stdout.split()[:2]
    text = (f"FROM docker.io/library/python:{major_minor}-slim\n"
            f"RUN pip install --no-cache-dir pytest=={pytest_version}\n")
    lock_path = Path(repo_root) / "environments" / "python" / "requirements.lock"
    lock_bytes = b""
    if lock_path.is_file():
        lock_bytes = lock_path.read_bytes()
        text += ("COPY requirements.lock /tmp/requirements.lock\n"
                 "RUN pip install --no-cache-dir -r /tmp/requirements.lock\n")
    digest = hashlib.sha256(text.encode("utf-8") + lock_bytes).hexdigest()[:12]
    tag = f"localhost/hotdocs-agent:{digest}"
    try:
        inspect = subprocess.run([engine, "image", "inspect", tag], capture_output=True,
                                 timeout=30)
        present = inspect.returncode == 0
    except subprocess.TimeoutExpired:
        present = False
    if present:
        return tag, None
    directory = tempfile.mkdtemp()
    try:
        Path(directory, "Containerfile").write_bytes(text.encode("utf-8"))
        if lock_path.is_file():
            Path(directory, "requirements.lock").write_bytes(lock_bytes)
        build = subprocess.run(
            [engine, "build", "--tag", tag, "--file", f"{directory}/Containerfile", directory],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    finally:
        shutil.rmtree(directory, ignore_errors=True)
    if build.returncode != 0:
        lines = [line.strip() for line in build.stdout.splitlines() if line.strip()]
        last = lines[-1] if lines else ""
        return None, f"agentic sandbox: image build failed: {last}"
    return tag, None


def _remove_tree(root):
    os.chmod(root, 0o700)
    for dirpath, dirnames, _filenames in os.walk(root):
        for dirname in dirnames:
            path = os.path.join(dirpath, dirname)
            if not os.path.islink(path):
                os.chmod(path, 0o700)
    shutil.rmtree(root)


def _wait(proc):
    try:
        out, _ = proc.communicate(timeout=_RUN_SECONDS)
    except subprocess.TimeoutExpired as exc:
        return "timeout\n" + (exc.output or b"").decode("utf-8", "replace")
    return f"{proc.returncode}\n" + (out or b"").decode("utf-8", "replace")


def _host_limits():
    import resource
    resource.setrlimit(resource.RLIMIT_CPU, (_RUN_SECONDS, _RUN_SECONDS))
    resource.setrlimit(resource.RLIMIT_NOFILE, (256, 256))


class _Sandbox:
    def __init__(self, root, module, engine, image, python, isolation,
                 run_env, contained, prefix):
        self.root = root
        self.module = module
        self.engine = engine
        self.image = image
        self.python = python
        self.isolation = isolation
        self.run_env = run_env
        self.contained = contained
        self.prefix = prefix
        self.finished = False

    # -- paths ---------------------------------------------------------
    def _path_ok(self, path, writing):
        if path == "" or path.startswith("/"):
            return False
        parts = path.split("/")
        if ".." in parts:
            return False
        allowed = ("work", "scratch") if writing else ("bundle", "work", "scratch")
        if parts[0] not in allowed:
            return False
        clean = [p for p in parts if p not in ("", ".")]
        for i in range(1, len(clean) + 1):
            if os.path.islink(os.path.join(self.root, *clean[:i])):
                return False
        real = os.path.realpath(os.path.join(self.root, path))
        return real == self.root or real.startswith(self.root + os.sep)

    def _count_files(self):
        count = 0
        for top in ("work", "scratch"):
            for _dirpath, _dirnames, filenames in os.walk(os.path.join(self.root, top)):
                count += len(filenames)
        return count

    # -- tools ---------------------------------------------------------
    def execute(self, name, arguments):
        text, is_error = self._execute(name, arguments)
        if len(text) > _RESULT_LIMIT:
            text = text[:_RESULT_LIMIT] + "\n[truncated]"
        return text, is_error

    def _execute(self, name, arguments):
        try:
            if self.finished:
                return "already finished", True
            if name not in _TOOL_ARGS:
                return f"bad call: unknown tool {name}", True
            args = arguments if isinstance(arguments, dict) else {}
            for arg in _TOOL_ARGS[name]:
                if not isinstance(args.get(arg), str):
                    return f"bad call: missing {arg}", True
            if "path" in _TOOL_ARGS[name]:
                path = args["path"]
                if not self._path_ok(path, name in ("write_file", "delete_file")):
                    return f"path not allowed: {path}", True
            return getattr(self, "_tool_" + name)(args)
        except Exception as exc:  # execute never raises
            return f"{name} failed: {exc}", True

    def _tool_list_files(self, args):
        path = args["path"]
        target = os.path.join(self.root, path)
        if not os.path.isdir(target):
            return f"not found: {path}", True
        found = []
        for dirpath, _dirnames, filenames in os.walk(target):
            for filename in filenames:
                rel = os.path.relpath(os.path.join(dirpath, filename), self.root)
                found.append(rel.replace(os.sep, "/"))
        return "\n".join(sorted(found)), False

    def _tool_read_file(self, args):
        path = args["path"]
        target = os.path.join(self.root, path)
        if not os.path.isfile(target):
            return f"not found: {path}", True
        with open(target, "rb") as handle:
            return handle.read().decode("utf-8", "replace"), False

    def _tool_write_file(self, args):
        path = args["path"]
        data = args["content"].encode("utf-8")
        if len(data) > _CONTENT_LIMIT:
            return f"too large: {path} is {len(data)} bytes, limit {_CONTENT_LIMIT}", True
        target = os.path.join(self.root, path)
        if not os.path.lexists(target) and self._count_files() + 1 > _FILE_LIMIT:
            return f"too many files: limit {_FILE_LIMIT}", True
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target, "wb") as handle:
            handle.write(data)
        return f"wrote {path}", False

    def _tool_delete_file(self, args):
        path = args["path"]
        target = os.path.join(self.root, path)
        if not os.path.isfile(target):
            return f"not found: {path}", True
        os.remove(target)
        return f"deleted {path}", False

    def _tool_check_import(self, _args):
        return self._run(["-c", f"import {self.module}"])

    def _tool_run_scratch_tests(self, _args):
        return self._run(["-m", "pytest", "-q", "-p", "no:cacheprovider",
                          "--noconftest", "scratch"])

    def _tool_finish(self, _args):
        self.finished = True
        return "finished", False

    # -- running code ----------------------------------------------------
    def _run(self, inner):
        if self.isolation == "none":
            return _NO_ENGINE, True
        if self.engine is not None:
            return self._run_container(inner), False
        if not self.contained:
            work = Path(self.root) / "work"
            files = sorted(p.resolve() for p in work.rglob("*.py") if p.is_file())
            findings = self.run_env.unsafe_signals(files)
            if findings:
                return _REFUSAL.format(finding=findings[0]), True
        return self._run_host(inner), False

    def _run_container(self, inner):
        engine, kind = self.engine
        root = self.root
        name = "hotdocs-" + secrets.token_hex(6)
        user = ("--userns=keep-id" if kind == "podman"
                else f"--user={os.getuid()}:{os.getgid()}")
        cmd = [engine, "run", "--rm", "--name", name, "--pull=never"]
        cmd += _read_policy()
        cmd += [
            user,
            f"--volume={root}/bundle:/sandbox/bundle:ro",
            f"--volume={root}/work:/sandbox/work",
            f"--volume={root}/scratch:/sandbox/scratch",
            f"--volume={root}/tmp:/sandbox/tmp",
            "--workdir=/sandbox",
            "--env=HOME=/sandbox/tmp",
            "--env=TMPDIR=/sandbox/tmp",
            "--env=PYTHONPATH=/sandbox/work",
            "--env=PYTHONDONTWRITEBYTECODE=1",
            self.image,
            "python",
        ] + inner
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                start_new_session=True)
        try:
            return _wait(proc)
        finally:
            subprocess.run([engine, "rm", "--force", name],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if proc.poll() is None:
                proc.kill()
            proc.wait()

    def _run_host(self, inner):
        tmp = os.path.join(self.root, "tmp")
        env = {
            "PATH": "/usr/bin:/bin",
            "HOME": tmp,
            "TMPDIR": tmp,
            "PYTHONPATH": os.path.join(self.root, "work"),
            "PYTHONDONTWRITEBYTECODE": "1",
            "HOTDOCS_CONTAINED": "1",
        }
        cmd = list(self.prefix) + [self.python] + inner
        proc = subprocess.Popen(cmd, cwd=self.root, env=env, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, start_new_session=True,
                                preexec_fn=_host_limits)
        try:
            return _wait(proc)
        finally:
            if proc.poll() is None:
                self.run_env.kill_tree(proc.pid)
            proc.wait()


def _tools():
    tools = []
    for name, args in _TOOL_ARGS.items():
        tools.append({
            "name": name,
            "description": _TOOL_DESCRIPTIONS[name],
            "input_schema": {
                "type": "object",
                "properties": {arg: {"type": "string"} for arg in args},
                "required": list(args),
            },
        })
    return tools


def _system_text(module, assets):
    if assets:
        asset_text = (", plus each asset file the component declares: "
                      + ", ".join(f"work/{p}" for p in assets))
    else:
        asset_text = " (the component declares no asset files)"
    return (
        "You are generating the code of one software component inside a sandbox.\n\n"
        "Sandbox layout (every tool path is relative to the sandbox root, written with /):\n"
        "- bundle/: the component's spec bundle, one read-only file per section.\n"
        f"- work/: your only output. It must hold work/{module}.py or "
        f"work/{module}/__init__.py{asset_text}, and no other non-.py file.\n"
        "- scratch/: your own tests, run with pytest by run_scratch_tests. "
        "It is discarded and never kept.\n"
        "- tmp/: the HOME and TMPDIR of the code you run.\n\n"
        "You have no other access: no network, no repository, nothing outside these "
        f"directories. check_import runs `import {module}` with work/ on the Python "
        "path; run_scratch_tests runs pytest over scratch/.\n"
        "When the component is done, call the tool finish with a short summary.\n"
    )


def _prompt_text(module, names):
    lines = ["Your spec bundle is in these files, in this order:"]
    lines += [f"- {name}" for name in names]
    lines += [
        "",
        "Read every one of them with read_file before you write anything. Then write "
        f"the component `{module}` under work/, check it with check_import, write your "
        "own tests under scratch/ and run them with run_scratch_tests, revise until "
        "they pass, and call finish.",
    ]
    return "\n".join(lines)


def _result(gen, bundle, model, retry_feedback, files, error, refused,
            transcript_sha256, turns, tool_calls, isolation):
    return gen.GenerationResult(
        component_id=bundle["component_id"],
        spec_bundle_hash=bundle["spec_bundle_hash"],
        model=model,
        prompt_version=AGENT_PROMPT_VERSION,
        cache_hit=False,
        files=files,
        model_call_error=error,
        refused=refused,
        retry_feedback=retry_feedback,
        mode="agentic",
        transcript_sha256=transcript_sha256,
        turns=turns,
        tool_calls=tool_calls,
        isolation=isolation,
    )


def _candidate(root):
    work = os.path.join(root, "work")
    files = {}
    for dirpath, _dirnames, filenames in os.walk(work):
        for filename in filenames:
            full = os.path.join(dirpath, filename)
            if os.path.isfile(full) and not os.path.islink(full):
                files[os.path.relpath(full, work).replace(os.sep, "/")] = full
    return dict(sorted(files.items()))


def generate_agentic(bundle, model, retry_feedback=None, *, repo_root=None,
                     allow_unisolated_exec=False, max_turns=40, max_tool_calls=120,
                     wall_seconds=1800.0, claude_command="claude"):
    repo_root = Path(repo_root) if repo_root is not None else _tool_root()
    gen = _load(repo_root, "generator", "generator")
    component_id = bundle["component_id"]

    reason = gen.check_write_allowed(bundle, repo_root)
    if reason:
        return _result(gen, bundle, model, retry_feedback, {}, None, reason,
                       None, 0, 0, None)
    category, messages = gen.check_asset_environment(component_id, repo_root)
    if category:
        return _result(gen, bundle, model, retry_feedback, {},
                       {"category": category, "message": "\n".join(messages)}, None,
                       None, 0, 0, None)

    slug = _slug_of(component_id)
    module = slug.replace("-", "_")

    engine = _find_engine()
    image = None
    python = None
    run_env = None
    contained = True
    prefix = []
    if engine is not None:
        isolation = engine[1]
        python = _provision_python(repo_root)
        image, build_error = _make_image(engine[0], python, repo_root)
        if build_error is not None:
            return _result(gen, bundle, model, retry_feedback, {},
                           {"category": "environment", "message": build_error}, None,
                           None, 0, 0, isolation)
    elif allow_unisolated_exec:
        isolation = "unisolated"
        python = _provision_python(repo_root)
        run_env = _load(repo_root, "run-environment", "run_environment")
        box = run_env.containment()
        contained = bool(_get(box, "contained"))
        box_prefix = _get(box, "prefix")
        prefix = list(box_prefix()) if callable(box_prefix) else list(box_prefix or [])
    else:
        isolation = "none"

    sections = gen.render_prompt_sections(bundle, retry_feedback)
    root = os.path.realpath(tempfile.mkdtemp(prefix="hotdocs-agent-"))
    try:
        bundle_dir = os.path.join(root, "bundle")
        for sub in ("bundle", "work", "scratch", "tmp"):
            os.mkdir(os.path.join(root, sub))
        names = []
        for position, (title, text) in enumerate(sections, start=1):
            filename = f"{position:02d}-{_section_slug(title)}.md"
            target = os.path.join(bundle_dir, filename)
            with open(target, "wb") as handle:
                handle.write(text.encode("utf-8"))
            os.chmod(target, 0o444)
            names.append(f"bundle/{filename}")
        os.chmod(bundle_dir, 0o555)

        sandbox = _Sandbox(root, module, engine, image, python, isolation,
                           run_env, contained, prefix)
        endpoint = _load(repo_root, "llm-tool-endpoint", "llm_tool_endpoint")
        loop = endpoint.run_tool_loop(
            _system_text(module, _declared_assets(repo_root, slug)),
            _prompt_text(module, names),
            model,
            _tools(),
            sandbox.execute,
            max_turns=max_turns,
            max_tool_calls=max_tool_calls,
            wall_seconds=wall_seconds,
            repo_root=repo_root,
            claude_command=claude_command,
        )
        transcript = _get(loop, "transcript")
        turns = _get(loop, "turns")
        tool_calls = _get(loop, "tool_calls")
        stop = _get(loop, "stop")
        digest = "sha256:" + hashlib.sha256(
            json.dumps(transcript, sort_keys=True, default=str).encode("utf-8")).hexdigest()

        def done(files, error):
            return _result(gen, bundle, model, retry_feedback, files, error, None,
                           digest, turns, tool_calls, isolation)

        if not sandbox.finished:
            if stop == "error":
                return done({}, _get(loop, "model_call_error"))
            category = ("agent_budget_exhausted" if stop == "budget_exhausted"
                        else "agent_unfinished")
            return done({}, {"category": category,
                             "message": f"agent stopped ({stop}) without calling finish"})

        candidate = {}
        for rel, full in _candidate(root).items():
            with open(full, "rb") as handle:
                data = handle.read()
            try:
                candidate[rel] = data.decode("utf-8")
            except UnicodeDecodeError:
                return done({}, {"category": "undecodable_file",
                                 "message": f"work/{rel} is not valid UTF-8"})
        if f"{module}.py" not in candidate and f"{module}/__init__.py" not in candidate:
            return done({}, {"category": "missing_module",
                             "message": f"work/ holds neither {module}.py nor "
                                        f"{module}/__init__.py"})
        category, messages = gen.check_assets(component_id, candidate, repo_root=repo_root)
        if category:
            return done({}, {"category": category, "message": "\n".join(messages)})
        if bundle["hint_code"] is None:
            gen.write_files(component_id, candidate, repo_root=repo_root)
        return done(candidate, None)
    finally:
        _remove_tree(root)
