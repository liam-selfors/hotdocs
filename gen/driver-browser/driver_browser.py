"""Adapter of the `browser` test driver: a headless Chromium driven through
Playwright for Python, run in a helper process started from the driver's own
environment, so the test's process never imports Playwright."""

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

_HELPER = Path(__file__).with_name("driver_browser_helper.py")
_LOOPBACK = ("127.0.0.1", "localhost", "::1")
_CALL_SECONDS = 30
_SPEC = "specs/architecture/test-driver-browser.md"

_GUIDANCE = r"""### The fixture's API

The fixture is `browser`. It yields a session; each test gets its own
Chromium, started on the first `open` and closed at teardown. Every
method raises `BrowserError` (defined by the adapter) with the message
given, and every value crossing it is plain Python (`str`, `int`,
`bool`, `None`, `list`, `dict`, `Path`).

**Session**

- `open(target, *, width=1280, height=800, color_scheme="light") -> Page`
  — `color_scheme` is `"light"` or `"dark"`, the page's
  `prefers-color-scheme`, else `color_scheme is light or dark: <value>`;
  `target` is a
  file path (`str` or `Path`, absolute, or relative to the test's
  `tmp_path`) opened as a `file://` URL, or an `http://` URL whose host
  is `127.0.0.1`, `localhost` or `[::1]`. Anything else raises
  `only file paths and loopback URLs can be opened: <target>`; a missing
  file raises `no such file: <path>`, `<path>` its absolute path. Each
  `open` returns a new page; pages opened earlier stay open, each with
  its own reads, until `close()`. It returns once the page's `load`
  event has fired and two animation frames have passed.

**Page**

- `find(css=None, *, role=None, name=None, label=None, text=None, test_id=None) -> Element`
  — exactly one of `css`, `role`, `label`, `text`, `test_id`, else
  `find takes exactly one selector`; `name` only with `role`, matching
  the accessible name exactly. `text` matches an element's whole
  visible text, trimmed, exactly; `test_id` matches `data-testid`.
  An `Element` is a description, resolved each time it is used.
- `press(key)` — a key or chord as Playwright writes it (`"Escape"`,
  `"Control+K"`, `"/"`) to the focused element.
- `set_size(width, height)` — resizes the viewport, then two frames.
- `url() -> str`, `title() -> str`.
- `console_errors() -> list[str]` — in order, the text of every console
  message of type `error` and of every uncaught exception
  (`<name>: <message>`) since `open`.
- `blocked_requests() -> list[str]` — in order, the URL of every
  request refused under Isolation.
- `dialogs() -> list[str]` — in order, the message of every `alert`,
  `confirm` or `prompt`, each accepted with no input.
- `downloads() -> list[Path]` — in order, each file the page
  downloaded, saved under `<tmp_path>/downloads/` with its suggested
  name.
- `screenshot(name) -> Path` — a full-page PNG at
  `<tmp_path>/screenshots/<name>.png`. Its pixels are for people
  reading a failure; no criterion asserts on them (`D373`).

**Closing.** The session's `close()`, before it stops the browser, saves
a full-page PNG of each page still open, in the order they were opened,
as `<tmp_path>/screenshots/final-<n>.png`, `<n>` counting from `1`, so a
reviewer sees what every browser criterion left on screen (`D390`). A
page that cannot be captured is skipped, never an error; a second
`close()` saves nothing and does nothing.

**Element**

- Actions: `click(*, modifiers=())` (each of `"Shift"`, `"Alt"`,
  `"Control"`, `"Meta"`), `dblclick()`, `hover()`, `fill(text)`,
  `press(key)`, `select(value)` (a `<select>` option by value),
  `check()`, `uncheck()`, `wheel(dx, dy)` (the mouse over the element's
  centre, then a wheel event), `drag_by(dx, dy)` (press at the centre,
  move by `dx`, `dy` in 10 steps, release).
- Reads that need one element: `text() -> str` (the element's visible
  text, as below), `value() -> str`, `attribute(name) -> str | None`,
  `checked() -> bool`, `box() -> dict` (`{"x", "y", "width",
  "height"}` in viewport pixels, rounded to integers),
  `style(property) -> str` (the computed value of `property`, as
  `getComputedStyle(element).getPropertyValue(property)` returns it,
  stripped: a colour as `rgb(r, g, b)` or `rgba(r, g, b, a)`, a length
  in `px`, a custom property's value as declared).
- Reads over every match, never waiting: `count() -> int`,
  `texts() -> list[str]` (each match's visible text, as below),
  `visible() -> bool` (at least one match is visible).
- **Visible text** is the element's `innerText` with, on each line, every
  run of spaces and tabs made one space and the line stripped; blank
  lines are dropped, and the lines are joined with `"\n"` (`D397`). So
  `<pre>a\nb</pre>` reads `"a\nb"`, and a table row, whose cells
  `innerText` separates with tabs, reads `"customers email string"`.
- `nth(i) -> Element` (0-based, among matches in document order) and
  `find(...) -> Element` (as `Page.find`, within this element's single
  match).

Reading a member the lists above do not name, on the session, a page or
an element (not a name starting `__`), raises `DriverMisuse`, defined by
the adapter as a subclass of `AttributeError`, with the message
`browser driver: <Session|Page|Element> has no <member>; see specs/architecture/test-driver-browser.md`,
never a plain `AttributeError`: such a read is a mistake in the test,
and the verifier blames the test for it (`D399`).

An action, and a read that needs one element, waits up to 5 seconds
for exactly one match that is visible (and enabled, for an action);
`attribute` and `style` wait instead for exactly one match attached to
the page, visible or not, since an element with an empty box, such as a
vertical or horizontal SVG line, is never visible (`D393`). Otherwise
each raises `no element matches <selector>` or
`<n> elements match <selector>`, `<selector>` being the call as
written: `<kind>=<value>` with the value bare, then for a role with a
name ` name="<name>"` quoted, such as `css=li`, `label=Query` or
`role=button name="Add"`. An action returns after the
page's handlers for its events have run and two animation frames have
passed, so a read after it sees the result without waiting.

### Writing a test

Drive pages only through the `browser` fixture. Build the page with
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
    """A browser driver call failed; the message says why."""


class DriverMisuse(AttributeError):
    """A test read a member the browser driver does not have."""


def _env_dir(repo_root):
    return Path(repo_root) / ".hotdocs" / "env" / "driver-browser"


def _run(command, env):
    return subprocess.run(
        [str(part) for part in command],
        capture_output=True,
        text=True,
        errors="replace",
        env=env,
    )


def _detail(result):
    lines = [line.strip() for line in result.stderr.splitlines() if any(c.isalnum() for c in line)]
    return lines[-1] if lines else f"exit code {result.returncode}"


def _failed(step, result):
    return {
        "ok": False,
        "reason": f"browser environment: {step} failed: {_detail(result)}",
        "versions": {},
        "lockfile_sha256": None,
    }


def provision(repo_root):
    env_dir = _env_dir(repo_root)
    python = env_dir / "bin" / "python"
    env = dict(os.environ, PLAYWRIGHT_BROWSERS_PATH=str(env_dir / "browsers"))
    if not python.exists():
        result = _run([sys.executable, "-m", "venv", env_dir], env)
        if result.returncode:
            return _failed("creating the environment", result)
    version_command = [python, "-m", "playwright", "--version"]
    result = _run(version_command, env)
    if result.stdout.strip() != f"Version {PLAYWRIGHT_VERSION}":
        result = _run([python, "-m", "pip", "install", f"playwright=={PLAYWRIGHT_VERSION}"], env)
        if result.returncode:
            return _failed(f"installing playwright {PLAYWRIGHT_VERSION}", result)
        result = _run(version_command, env)
    playwright = result.stdout.strip().removeprefix("Version ")
    check_command = [python, _HELPER, "version"]
    check = _run(check_command, env)
    if check.returncode == 3:
        result = _run([python, "-m", "playwright", "install", "chromium"], env)
        if result.returncode:
            return _failed("installing chromium", result)
        check = _run(check_command, env)
    if check.returncode:
        return _failed("launching chromium", check)
    return {
        "ok": True,
        "reason": None,
        "versions": {"playwright": playwright, "chromium": check.stdout.strip()},
        "lockfile_sha256": None,
    }


def guidance():
    return {"test_author": _GUIDANCE}


def open_session(repo_root, work_dir):
    return Session(repo_root, work_dir)


class _Strict:
    def __getattr__(self, member):
        if member.startswith("__"):
            raise AttributeError(member)
        raise DriverMisuse(f"browser driver: {type(self).__name__} has no {member}; see {_SPEC}")


def _selector(css, role, name, label, text, test_id):
    given = {"css": css, "role": role, "label": label, "text": text, "test_id": test_id}
    chosen = [(kind, value) for kind, value in given.items() if value is not None]
    if len(chosen) != 1 or (name is not None and role is None):
        raise BrowserError("find takes exactly one selector")
    kind, value = chosen[0]
    describe = f"{kind}={value}" + (f' name="{name}"' if name is not None else "")
    return {"kind": kind, "value": value, "name": name}, describe


class Session(_Strict):
    def __init__(self, repo_root, work_dir):
        self._repo_root = Path(repo_root)
        self._work_dir = Path(work_dir)
        self._proc = None
        self._replies = None

    def _start(self):
        env_dir = _env_dir(self._repo_root)
        self._proc = subprocess.Popen(
            [str(env_dir / "bin" / "python"), str(_HELPER), "serve", str(self._work_dir)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
            cwd=str(self._work_dir),
            env={
                "PATH": os.environ.get("PATH", os.defpath),
                "HOME": str(self._work_dir),
                "PLAYWRIGHT_BROWSERS_PATH": str(env_dir / "browsers"),
            },
        )
        replies = queue.Queue()
        stdout = self._proc.stdout

        def read():
            for line in stdout:
                replies.put(line)

        threading.Thread(target=read, daemon=True).start()
        self._replies = replies

    def _call(self, message):
        self._proc.stdin.write(json.dumps(message) + "\n")
        self._proc.stdin.flush()
        try:
            line = self._replies.get(timeout=_CALL_SECONDS)
        except queue.Empty:
            self._proc.kill()
            self._proc.wait()
            self._proc = None
            raise BrowserError(f"timed out after {_CALL_SECONDS} seconds") from None
        reply = json.loads(line)
        if "error" in reply:
            raise BrowserError(reply["error"])
        return reply["value"]

    def _target(self, target):
        is_url = isinstance(target, str) and urlsplit(target).scheme != ""
        if isinstance(target, Path) or (isinstance(target, str) and not is_url):
            path = (self._work_dir / target).absolute()
            if not path.exists():
                raise BrowserError(f"no such file: {path}")
            return path.as_uri(), str(path.parent)
        if is_url and urlsplit(target).scheme == "http" and urlsplit(target).hostname in _LOOPBACK:
            return target, None
        raise BrowserError(f"only file paths and loopback URLs can be opened: {target}")

    def open(self, target, *, width=1280, height=800, color_scheme="light"):
        if color_scheme not in ("light", "dark"):
            raise BrowserError(f"color_scheme is light or dark: {color_scheme}")
        url, base_dir = self._target(target)
        if self._proc is None:
            self._start()
        page_id = self._call(
            {
                "op": "open",
                "url": url,
                "base_dir": base_dir,
                "width": width,
                "height": height,
                "color_scheme": color_scheme,
            }
        )
        return Page(self, page_id)

    def close(self):
        if self._proc is not None:
            self._call({"op": "close"})
            self._proc.wait()
            self._proc = None


class Page(_Strict):
    def __init__(self, session, page_id):
        self._session = session
        self._id = page_id

    def _call(self, method, *args):
        return self._session._call({"op": "page", "page": self._id, "method": method, "args": list(args)})

    def find(self, css=None, *, role=None, name=None, label=None, text=None, test_id=None):
        step, describe = _selector(css, role, name, label, text, test_id)
        return Element(self, [step], describe)

    def press(self, key):
        self._call("press", key)

    def set_size(self, width, height):
        self._call("set_size", width, height)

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
        return [Path(path) for path in self._call("downloads")]

    def screenshot(self, name):
        return Path(self._call("screenshot", name))


class Element(_Strict):
    def __init__(self, page, chain, describe):
        self._page = page
        self._chain = chain
        self._describe = describe

    def _call(self, method, *args):
        return self._page._session._call(
            {
                "op": "element",
                "page": self._page._id,
                "chain": self._chain,
                "describe": self._describe,
                "method": method,
                "args": list(args),
            }
        )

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

    def count(self):
        return self._call("count")

    def texts(self):
        return self._call("texts")

    def visible(self):
        return self._call("visible")

    def nth(self, i):
        return Element(self._page, self._chain + [{"kind": "nth", "value": i, "name": None}], self._describe)

    def find(self, css=None, *, role=None, name=None, label=None, text=None, test_id=None):
        step, describe = _selector(css, role, name, label, text, test_id)
        return Element(self._page, self._chain + [step], describe)
