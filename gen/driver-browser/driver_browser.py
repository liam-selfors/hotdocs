"""Adapter for the `browser` test driver: a headless Chromium driven through
Playwright for Python, run in a helper process started from the driver's own
environment interpreter. The test's own process never imports Playwright."""

import json
import os
import queue
import re
import subprocess
import sys
import threading
from pathlib import Path
from urllib.parse import urlsplit

NAME = "browser"
FIXTURE = "browser"
PLAYWRIGHT_VERSION = "1.64.1"

TIMEOUT = 30
LOOPBACK = ("127.0.0.1", "localhost", "::1")
DEFINITION = "specs/architecture/test-driver-browser.md"
HELPER = Path(__file__).with_name("driver_browser_helper.py")
_SCHEME = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")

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
    """A failure of the browser driver, carrying the message the API states."""


class DriverMisuse(AttributeError):
    """A read of a member the browser driver's API does not name."""


class _StepFailed(Exception):
    pass


def _env_dir(repo_root):
    return Path(repo_root).absolute() / ".hotdocs" / "env" / "driver-browser"


def _last_line(text):
    return next((line.strip() for line in reversed(text.splitlines()) if line.strip()), "")


def _run(cmd, env):
    return subprocess.run([str(part) for part in cmd], capture_output=True, text=True, env=env)


def _step(cmd, env):
    done = _run(cmd, env)
    if done.returncode != 0:
        raise _StepFailed(_last_line(done.stderr))
    return done


def _playwright_version(python, env):
    return _run([python, "-m", "playwright", "--version"], env).stdout.strip().removeprefix("Version ")


def provision(repo_root):
    env_dir = _env_dir(repo_root)
    python = env_dir / "bin" / "python"
    env = {**os.environ, "PLAYWRIGHT_BROWSERS_PATH": str(env_dir / "browsers")}
    try:
        if not python.exists():
            _step([sys.executable, "-m", "venv", env_dir], env)
        playwright = _playwright_version(python, env)
        if playwright != PLAYWRIGHT_VERSION:
            _step([python, "-m", "pip", "install", f"playwright=={PLAYWRIGHT_VERSION}"], env)
            playwright = _playwright_version(python, env)
        chromium = _run([python, HELPER, "version"], env)
        if chromium.returncode != 0:
            _step([python, "-m", "playwright", "install", "chromium"], env)
            chromium = _step([python, HELPER, "version"], env)
    except Exception as exc:
        return {
            "ok": False,
            "reason": f"browser environment: {exc}",
            "versions": {},
            "lockfile_sha256": None,
        }
    return {
        "ok": True,
        "reason": "",
        "versions": {"playwright": playwright, "chromium": chromium.stdout.strip()},
        "lockfile_sha256": None,
    }


def guidance():
    return {"test_author": _GUIDANCE.strip()}


def open_session(repo_root, work_dir):
    return Session(repo_root, work_dir)


def _pump(stream, replies):
    for line in stream:
        replies.put(line)


class _Helper:
    def __init__(self, repo_root, work_dir):
        env_dir = _env_dir(repo_root)
        self.proc = subprocess.Popen(
            [str(env_dir / "bin" / "python"), str(HELPER), "serve", str(work_dir)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
            cwd=str(work_dir),
            env={
                "PATH": os.environ.get("PATH", ""),
                "HOME": str(work_dir),
                "PLAYWRIGHT_BROWSERS_PATH": str(env_dir / "browsers"),
            },
        )
        self.replies = queue.Queue()
        threading.Thread(target=_pump, args=(self.proc.stdout, self.replies), daemon=True).start()


def _call(session, request):
    helper = session["helper"]
    helper.proc.stdin.write(json.dumps(request) + "\n")
    helper.proc.stdin.flush()
    try:
        line = helper.replies.get(timeout=TIMEOUT)
    except queue.Empty:
        helper.proc.kill()
        helper.proc.wait()
        session["helper"] = None
        raise BrowserError(f"timed out after {TIMEOUT} seconds") from None
    reply = json.loads(line)
    if not reply["ok"]:
        raise BrowserError(reply["error"])
    return reply["value"]


def _target(target, work_dir):
    if isinstance(target, str) and _SCHEME.match(target):
        parts = urlsplit(target)
        if parts.scheme == "http" and parts.hostname in LOOPBACK:
            return target, None
        raise BrowserError(f"only file paths and loopback URLs can be opened: {target}")
    path = work_dir / target
    if not path.exists():
        raise BrowserError(f"no such file: {path}")
    return path.as_uri(), str(path.parent.resolve())


def _selector(css, role, name, label, text, test_id):
    given = [
        (kind, value)
        for kind, value in (("css", css), ("role", role), ("label", label), ("text", text), ("test_id", test_id))
        if value is not None
    ]
    if len(given) != 1:
        raise BrowserError("find takes exactly one selector")
    kind, value = given[0]
    written = f"{kind}={value}"
    if kind == "role" and name is not None:
        written += f' name="{name}"'
    return {"kind": kind, "value": value, "name": name}, written


class _Driven:
    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        raise DriverMisuse(f"browser driver: {type(self).__name__} has no {name}; see {DEFINITION}")


class Session(_Driven):
    def __init__(self, repo_root, work_dir):
        self.__state__ = {"repo_root": repo_root, "work_dir": Path(work_dir), "helper": None}

    def open(self, target, *, width=1280, height=800, color_scheme="light"):
        state = self.__state__
        if color_scheme not in ("light", "dark"):
            raise BrowserError(f"color_scheme is light or dark: {color_scheme}")
        url, folder = _target(target, state["work_dir"])
        if state["helper"] is None:
            state["helper"] = _Helper(state["repo_root"], state["work_dir"])
        page_id = _call(state, {
            "op": "open",
            "url": url,
            "dir": folder,
            "width": width,
            "height": height,
            "color_scheme": color_scheme,
        })
        return Page(state, page_id)

    def close(self):
        state = self.__state__
        if state["helper"] is not None:
            _call(state, {"op": "close"})
            proc = state["helper"].proc
            proc.stdin.close()
            proc.wait()
            state["helper"] = None


def _page_call(page, method, *args):
    state = page.__state__
    return _call(state["session"], {"op": "page", "page": state["page"], "method": method, "args": list(args)})


class Page(_Driven):
    def __init__(self, session, page_id):
        self.__state__ = {"session": session, "page": page_id}

    def find(self, css=None, *, role=None, name=None, label=None, text=None, test_id=None):
        step, written = _selector(css, role, name, label, text, test_id)
        return Element(self.__state__, [step], written)

    def press(self, key):
        _page_call(self, "press", key)

    def set_size(self, width, height):
        _page_call(self, "set_size", width, height)

    def url(self):
        return _page_call(self, "url")

    def title(self):
        return _page_call(self, "title")

    def console_errors(self):
        return _page_call(self, "console_errors")

    def blocked_requests(self):
        return _page_call(self, "blocked_requests")

    def dialogs(self):
        return _page_call(self, "dialogs")

    def downloads(self):
        return [Path(path) for path in _page_call(self, "downloads")]

    def screenshot(self, name):
        return Path(_page_call(self, "screenshot", name))


def _element_call(element, op, method, *args):
    state = element.__state__
    page = state["page"]
    return _call(page["session"], {
        "op": op,
        "page": page["page"],
        "steps": state["steps"],
        "selector": state["selector"],
        "method": method,
        "args": list(args),
    })


class Element(_Driven):
    def __init__(self, page, steps, selector):
        self.__state__ = {"page": page, "steps": steps, "selector": selector}

    def click(self, *, modifiers=()):
        _element_call(self, "one", "click", list(modifiers))

    def dblclick(self):
        _element_call(self, "one", "dblclick")

    def hover(self):
        _element_call(self, "one", "hover")

    def fill(self, text):
        _element_call(self, "one", "fill", text)

    def press(self, key):
        _element_call(self, "one", "press", key)

    def select(self, value):
        _element_call(self, "one", "select", value)

    def check(self):
        _element_call(self, "one", "check")

    def uncheck(self):
        _element_call(self, "one", "uncheck")

    def wheel(self, dx, dy):
        _element_call(self, "one", "wheel", dx, dy)

    def drag_by(self, dx, dy):
        _element_call(self, "one", "drag_by", dx, dy)

    def text(self):
        return _element_call(self, "one", "text")

    def value(self):
        return _element_call(self, "one", "value")

    def attribute(self, name):
        return _element_call(self, "one", "attribute", name)

    def checked(self):
        return _element_call(self, "one", "checked")

    def box(self):
        return _element_call(self, "one", "box")

    def style(self, property):
        return _element_call(self, "one", "style", property)

    def count(self):
        return _element_call(self, "all", "count")

    def texts(self):
        return _element_call(self, "all", "texts")

    def visible(self):
        return _element_call(self, "all", "visible")

    def nth(self, i):
        state = self.__state__
        return Element(
            state["page"],
            state["steps"] + [{"kind": "nth", "value": i, "name": None}],
            f"{state['selector']} >> nth={i}",
        )

    def find(self, css=None, *, role=None, name=None, label=None, text=None, test_id=None):
        state = self.__state__
        step, written = _selector(css, role, name, label, text, test_id)
        return Element(state["page"], state["steps"] + [step], f"{state['selector']} >> {written}")
