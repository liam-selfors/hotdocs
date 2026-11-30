"""Adapter for the `browser` test driver: a headless Chromium driven
through Playwright for Python, running in a helper process of its own."""

import json
import os
import queue
import subprocess
import sys
import threading
from pathlib import Path
from urllib.parse import urlsplit

NAME = "browser"
FIXTURE = "browser"
PLAYWRIGHT_VERSION = "1.64.1"

CALL_TIMEOUT = 30
LOOPBACK_HOSTS = ("127.0.0.1", "localhost", "::1")
HELPER = Path(__file__).with_name("driver_browser_helper.py")

TEST_AUTHOR_GUIDANCE = """Drive pages only through the `browser` fixture. Build the page with
the component's own code, writing into `tmp_path`, then open it:

    write_site(model, tmp_path)            # the component's function
    page = browser.open(tmp_path / "index.html")
    page.find(role="tab", name="Dictionary").click()
    page.find(label="Filter columns").fill("email")
    assert page.find(css="#dictionary tbody tr").texts() == ["customers email string"]
    assert page.console_errors() == []

For a server, start it with the component's own function on port 0 in
a thread, open `http://127.0.0.1:<port>/`, and stop it in a `finally`.
Find elements the way a user would: by role and accessible name, label
or visible text; use `css` or `test_id` only for what the interface
names by id or class. Assert on what the page shows (`text`, `texts`,
`count`, `visible`, `value`, `attribute`, `url`, and `style` for a
look the criterion states) and on `console_errors()`, never on pixels
or on `screenshot` files. Every
selector and expected text comes from the criterion, the requirement
or the interface; a criterion that needs one they do not state is a
spec gap, not something to guess. Do not import Playwright, start a
browser, or open any URL beyond a file in `tmp_path` or a loopback
server the test started. Catch failures as
`pytest.raises(Exception, match=...)` on the message."""


class BrowserError(Exception):
    pass


def _env_dir(repo_root):
    return Path(repo_root) / ".hotdocs" / "env" / "driver-browser"


def _env_python(env_dir):
    return env_dir / "bin" / "python"


# ---------------------------------------------------------------- provision


def _failed(reason):
    return {"ok": False, "reason": reason, "versions": {}, "lockfile_sha256": None}


def _run(cmd, env):
    done = subprocess.run(cmd, capture_output=True, text=True, env=env)
    lines = [line.strip() for line in done.stderr.splitlines() if line.strip()]
    return done.returncode, done.stdout, f"browser environment: {(lines or [''])[-1]}"


def _provision(repo_root):
    env_dir = _env_dir(repo_root)
    python = _env_python(env_dir)
    env = dict(os.environ, PLAYWRIGHT_BROWSERS_PATH=str(env_dir / "browsers"))

    if not python.exists():
        code, _, reason = _run([sys.executable, "-m", "venv", str(env_dir)], env)
        if code != 0:
            return _failed(reason)

    version_cmd = [str(python), "-m", "playwright", "--version"]
    code, out, _ = _run(version_cmd, env)
    if code != 0 or out.strip().removeprefix("Version ") != PLAYWRIGHT_VERSION:
        code, _, reason = _run(
            [str(python), "-m", "pip", "install", f"playwright=={PLAYWRIGHT_VERSION}"], env
        )
        if code != 0:
            return _failed(reason)
        code, out, reason = _run(version_cmd, env)
        if code != 0:
            return _failed(reason)
    playwright_version = out.strip().removeprefix("Version ")

    if not any((env_dir / "browsers").glob("chromium-*")):
        code, _, reason = _run([str(python), "-m", "playwright", "install", "chromium"], env)
        if code != 0:
            return _failed(reason)

    code, out, reason = _run([str(python), str(HELPER), "--chromium-version"], env)
    if code != 0:
        return _failed(reason)

    return {
        "ok": True,
        "reason": None,
        "versions": {"playwright": playwright_version, "chromium": out.strip()},
        "lockfile_sha256": None,
    }


def provision(repo_root):
    if sys.version_info < (3, 11):
        return _failed("browser needs python >= 3.11")
    try:
        return _provision(Path(repo_root))
    except Exception as exc:
        return _failed(f"browser environment: {exc}")


def guidance():
    return {"test_author": TEST_AUTHOR_GUIDANCE.strip()}


# ---------------------------------------------------------------- session


def _pump(stream, lines):
    for line in stream:
        lines.put(line)


def _selector(css, role, name, label, text, test_id):
    given = [
        (kind, value)
        for kind, value in (
            ("css", css),
            ("role", role),
            ("label", label),
            ("text", text),
            ("test_id", test_id),
        )
        if value is not None
    ]
    if len(given) != 1 or (name is not None and given[0][0] != "role"):
        raise BrowserError("find takes exactly one selector")
    kind, value = given[0]
    desc = f"{kind}={value}"
    if name is not None:
        desc += f' name="{name}"'
    return {"kind": kind, "value": value, "name": name}, desc


class Session:
    def __init__(self, repo_root, work_dir):
        self._repo_root = Path(repo_root)
        self._work_dir = Path(work_dir)
        self._proc = None
        self._lines = None
        self._closed = False

    def _start(self):
        env_dir = _env_dir(self._repo_root)
        env = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": str(self._work_dir),
            "PLAYWRIGHT_BROWSERS_PATH": str(env_dir / "browsers"),
        }
        self._proc = subprocess.Popen(
            [str(_env_python(env_dir)), str(HELPER), str(self._work_dir)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
            env=env,
            cwd=str(self._work_dir),
        )
        self._lines = queue.Queue()
        threading.Thread(
            target=_pump, args=(self._proc.stdout, self._lines), daemon=True
        ).start()

    def _call(self, op, **args):
        self._proc.stdin.write(json.dumps(dict(args, op=op)) + "\n")
        self._proc.stdin.flush()
        try:
            line = self._lines.get(timeout=CALL_TIMEOUT)
        except queue.Empty:
            self._proc.kill()
            self._proc.wait()
            self._closed = True
            raise BrowserError("timed out after 30 seconds") from None
        reply = json.loads(line)
        if not reply["ok"]:
            raise BrowserError(reply["error"])
        return reply["value"]

    def _resolve(self, target):
        if isinstance(target, Path) or (
            isinstance(target, str) and not urlsplit(target).scheme
        ):
            path = Path(target)
            if not path.is_absolute():
                path = self._work_dir / path
            if not path.exists():
                raise BrowserError(f"no such file: {path}")
            return path.as_uri(), str(path.parent)
        if (
            isinstance(target, str)
            and urlsplit(target).scheme == "http"
            and urlsplit(target).hostname in LOOPBACK_HOSTS
        ):
            return target, None
        raise BrowserError(f"only file paths and loopback URLs can be opened: {target}")

    def open(self, target, *, width=1280, height=800, color_scheme="light"):
        if color_scheme not in ("light", "dark"):
            raise BrowserError(f"color_scheme is light or dark: {color_scheme}")
        url, directory = self._resolve(target)
        if self._proc is None:
            self._start()
        page_id = self._call(
            "open",
            url=url,
            dir=directory,
            width=width,
            height=height,
            color_scheme=color_scheme,
        )
        return Page(self, page_id)

    def close(self):
        if self._proc is not None and not self._closed:
            self._closed = True
            self._call("close")
            self._proc.wait()


class Page:
    def __init__(self, session, page_id):
        self._session = session
        self._id = page_id

    def _call(self, op, **args):
        return self._session._call(op, page=self._id, **args)

    def find(self, css=None, *, role=None, name=None, label=None, text=None, test_id=None):
        step, desc = _selector(css, role, name, label, text, test_id)
        return Element(self, [step], desc)

    def press(self, key):
        self._call("press", key=key)

    def set_size(self, width, height):
        self._call("set_size", width=width, height=height)

    def url(self):
        return self._call("url")

    def title(self):
        return self._call("title")

    def console_errors(self):
        return self._call("console_errors")

    def blocked_requests(self):
        return self._call("blocked_requests")

    def dialogs(self):
        return self._call("dialogs")

    def downloads(self):
        return [Path(p) for p in self._call("downloads")]

    def screenshot(self, name):
        return Path(self._call("screenshot", name=name))


class Element:
    def __init__(self, page, steps, desc):
        self._page = page
        self._steps = steps
        self._desc = desc

    def _call(self, method, *args):
        return self._page._call(
            "element", steps=self._steps, desc=self._desc, method=method, args=list(args)
        )

    # actions
    def click(self, *, modifiers=()):
        self._call("click", list(modifiers))

    def dblclick(self):
        self._call("dblclick")

    def hover(self):
        self._call("hover")

    def fill(self, text):
        self._call("fill", text)

    def press(self, key):
        self._call("press", key)

    def select(self, value):
        self._call("select", value)

    def check(self):
        self._call("check")

    def uncheck(self):
        self._call("uncheck")

    def wheel(self, dx, dy):
        self._call("wheel", dx, dy)

    def drag_by(self, dx, dy):
        self._call("drag_by", dx, dy)

    # reads that need one element
    def text(self):
        return self._call("text")

    def value(self):
        return self._call("value")

    def attribute(self, name):
        return self._call("attribute", name)

    def checked(self):
        return self._call("checked")

    def box(self):
        return self._call("box")

    def style(self, property):
        return self._call("style", property)

    # reads over every match
    def count(self):
        return self._call("count")

    def texts(self):
        return self._call("texts")

    def visible(self):
        return self._call("visible")

    # narrowing
    def nth(self, i):
        return Element(self._page, self._steps + [{"nth": i}], self._desc)

    def find(self, css=None, *, role=None, name=None, label=None, text=None, test_id=None):
        step, desc = _selector(css, role, name, label, text, test_id)
        return Element(self._page, self._steps + [step], desc)


def open_session(repo_root, work_dir):
    return Session(repo_root, work_dir)
