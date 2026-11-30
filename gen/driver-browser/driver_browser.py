"""Adapter of the `browser` test driver (comp-driver-browser).

The test's own process never imports Playwright: every browser call is
sent, one JSON object per line, to a helper process started from the
driver environment's interpreter running `driver_browser_helper.py`.
"""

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

_TIMEOUT = "timed out after 30 seconds"
_LOOPBACK = {"127.0.0.1", "localhost", "::1"}
_HELPER = Path(__file__).with_name("driver_browser_helper.py")

_GUIDANCE = """Drive pages only through the `browser` fixture. Build the page with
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
    """Raised by every session, page and element method."""


class DriverMisuse(AttributeError):
    """Reading a member the driver does not define."""


def _misuse(owner, name):
    if name.startswith("__"):
        raise AttributeError(name)
    raise DriverMisuse(
        f"browser driver: {owner} has no {name}; "
        "see specs/architecture/test-driver-browser.md"
    )


def _env_dir(repo_root):
    return Path(repo_root) / ".hotdocs" / "env" / "driver-browser"


# ---------------------------------------------------------------- provision


class _StepFailed(Exception):
    pass


def _last_line(text):
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return lines[-1] if lines else ""


def _run(cmd, env=None):
    return subprocess.run(
        [str(part) for part in cmd], capture_output=True, text=True, env=env
    )


def _step(cmd, env=None):
    result = _run(cmd, env)
    if result.returncode != 0:
        raise _StepFailed(_last_line(result.stderr))
    return result.stdout.strip()


def provision(repo_root):
    env_dir = _env_dir(repo_root)
    python = env_dir / "bin" / "python"
    browsers_env = {**os.environ, "PLAYWRIGHT_BROWSERS_PATH": str(env_dir / "browsers")}
    version_cmd = [python, _HELPER, "--version"]
    try:
        if not python.exists():
            _step([sys.executable, "-m", "venv", env_dir])
        check = _run([python, "-m", "playwright", "--version"])
        if check.stdout.strip() != f"Version {PLAYWRIGHT_VERSION}":
            _step([python, "-m", "pip", "install", f"playwright=={PLAYWRIGHT_VERSION}"])
        playwright = _step([python, "-m", "playwright", "--version"]).removeprefix("Version ")
        check = _run(version_cmd, browsers_env)
        if check.returncode != 0:
            _step([python, "-m", "playwright", "install", "chromium"], browsers_env)
            chromium = _step(version_cmd, browsers_env)
        else:
            chromium = check.stdout.strip()
    except Exception as exc:
        return {
            "ok": False,
            "reason": f"browser environment: {exc}",
            "versions": {},
            "lockfile_sha256": None,
        }
    return {
        "ok": True,
        "reason": None,
        "versions": {"playwright": playwright, "chromium": chromium},
        "lockfile_sha256": None,
    }


def guidance():
    return {"test_author": _GUIDANCE}


# ------------------------------------------------------------------ session


def _read_lines(stream, lines):
    for line in stream:
        lines.put(line)
    lines.put(None)


class Session:
    def __init__(self, repo_root, work_dir):
        self._repo_root = Path(repo_root)
        self._work_dir = Path(work_dir)
        self._proc = None
        self._lines = queue.Queue()
        self._ended = None

    def __getattr__(self, name):
        return _misuse("Session", name)

    def _start(self):
        env_dir = _env_dir(self._repo_root)
        self._proc = subprocess.Popen(
            [str(env_dir / "bin" / "python"), str(_HELPER), str(self._work_dir)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
            cwd=str(self._work_dir),
            env={
                "PATH": os.environ.get("PATH", ""),
                "HOME": str(self._work_dir),
                "PLAYWRIGHT_BROWSERS_PATH": str(env_dir / "browsers"),
            },
        )
        threading.Thread(
            target=_read_lines, args=(self._proc.stdout, self._lines), daemon=True
        ).start()

    def _exchange(self, message):
        self._proc.stdin.write(json.dumps(message) + "\n")
        self._proc.stdin.flush()
        try:
            line = self._lines.get(timeout=30)
        except queue.Empty:
            self._proc.kill()
            self._proc.wait()
            self._ended = _TIMEOUT
            raise BrowserError(_TIMEOUT) from None
        if line is None:
            raise BrowserError("browser helper exited")
        reply = json.loads(line)
        if reply.get("error") is not None:
            raise BrowserError(reply["error"])
        return reply.get("value")

    def _call(self, message):
        if self._ended:
            raise BrowserError(self._ended)
        if self._proc is None:
            self._start()
        return self._exchange(message)

    def _target(self, target):
        if isinstance(target, str):
            parts = urlsplit(target)
            if parts.scheme:
                if parts.scheme == "http" and parts.hostname in _LOOPBACK:
                    return target, None
                raise BrowserError(
                    f"only file paths and loopback URLs can be opened: {target}"
                )
        path = Path(self._work_dir, target)
        if not path.exists():
            raise BrowserError(f"no such file: {path}")
        real = Path(os.path.realpath(path))
        return real.as_uri(), str(real.parent)

    def open(self, target, *, width=1280, height=800, color_scheme="light"):
        if color_scheme not in ("light", "dark"):
            raise BrowserError(f"color_scheme is light or dark: {color_scheme}")
        url, base = self._target(target)
        page_id = self._call(
            {
                "op": "open",
                "url": url,
                "base": base,
                "width": width,
                "height": height,
                "color_scheme": color_scheme,
            }
        )
        return Page(self, page_id)

    def close(self):
        if self._ended:
            return
        proc = self._proc
        if proc is not None:
            self._exchange({"op": "close"})
            proc.stdin.close()
            proc.wait()
        self._ended = "session is closed"


def open_session(repo_root, work_dir):
    return Session(repo_root, work_dir)


# --------------------------------------------------------------------- page


def _find(page, chain, css, role, name, label, text, test_id):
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
    if len(given) != 1 or (name is not None and role is None):
        raise BrowserError("find takes exactly one selector")
    kind, value = given[0]
    desc = f"{kind}={value}"
    if name is not None:
        desc += f' name="{name}"'
    return Element(page, chain + [{"kind": kind, "value": value, "name": name}], desc)


class Page:
    def __init__(self, session, page_id):
        self._session = session
        self._id = page_id

    def __getattr__(self, name):
        return _misuse("Page", name)

    def _do(self, op, **args):
        return self._session._call({"op": op, "page": self._id, **args})

    def find(self, css=None, *, role=None, name=None, label=None, text=None, test_id=None):
        return _find(self, [], css, role, name, label, text, test_id)

    def press(self, key):
        self._do("press", key=key)

    def set_size(self, width, height):
        self._do("set_size", width=width, height=height)

    def url(self):
        return self._do("url")

    def title(self):
        return self._do("title")

    def console_errors(self):
        return self._do("console_errors")

    def blocked_requests(self):
        return self._do("blocked_requests")

    def dialogs(self):
        return self._do("dialogs")

    def downloads(self):
        return [Path(path) for path in self._do("downloads")]

    def screenshot(self, name):
        return Path(self._do("screenshot", name=name))


# ------------------------------------------------------------------ element


class Element:
    def __init__(self, page, chain, desc):
        self._page = page
        self._chain = chain
        self._desc = desc

    def __getattr__(self, name):
        return _misuse("Element", name)

    def _do(self, method, **args):
        return self._page._do(
            "element", chain=self._chain, desc=self._desc, method=method, args=args
        )

    def click(self, *, modifiers=()):
        self._do("click", modifiers=list(modifiers))

    def dblclick(self):
        self._do("dblclick")

    def hover(self):
        self._do("hover")

    def fill(self, text):
        self._do("fill", text=text)

    def press(self, key):
        self._do("press", key=key)

    def select(self, value):
        self._do("select", value=value)

    def check(self):
        self._do("check")

    def uncheck(self):
        self._do("uncheck")

    def wheel(self, dx, dy):
        self._do("wheel", dx=dx, dy=dy)

    def drag_by(self, dx, dy):
        self._do("drag_by", dx=dx, dy=dy)

    def text(self):
        return self._do("text")

    def value(self):
        return self._do("value")

    def attribute(self, name):
        return self._do("attribute", name=name)

    def checked(self):
        return self._do("checked")

    def box(self):
        return self._do("box")

    def style(self, property):
        return self._do("style", property=property)

    def count(self):
        return self._do("count")

    def texts(self):
        return self._do("texts")

    def visible(self):
        return self._do("visible")

    def nth(self, i):
        return Element(self._page, self._chain + [{"nth": i}], self._desc)

    def find(self, css=None, *, role=None, name=None, label=None, text=None, test_id=None):
        return _find(self._page, self._chain, css, role, name, label, text, test_id)
