"""Playwright side of the browser driver, run from the driver environment's
interpreter: `version` checks Chromium; `serve <work_dir>` answers one JSON
request per line on stdin with one JSON reply per line on stdout."""

import json
import os
import re
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import url2pathname

LOOPBACK = ("127.0.0.1", "localhost", "::1")
FRAMES = "() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(() => r(null))))"
STYLE = "(e, p) => getComputedStyle(e).getPropertyValue(p)"
WAIT_SECONDS = 5
ACTION_TIMEOUT = 5000


class Failure(Exception):
    pass


def version():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as playwright:
        if not os.path.exists(playwright.chromium.executable_path):
            sys.exit(3)
        browser = playwright.chromium.launch(timeout=120000)
        print(browser.version)
        browser.close()


def visible_text(text):
    lines = (re.sub(r"[ \t]+", " ", line).strip() for line in text.split("\n"))
    return "\n".join(line for line in lines if line)


def frames(page):
    try:
        page.evaluate(FRAMES)
    except Exception:
        pass


def allowed(url, base_dir):
    parts = urlsplit(url)
    if parts.scheme in ("data", "blob"):
        return True
    if parts.scheme == "http":
        return parts.hostname in LOOPBACK
    if parts.scheme == "file" and base_dir is not None:
        return Path(url2pathname(parts.path)).is_relative_to(base_dir)
    return False


class PageState:
    def __init__(self, page, base_dir, work_dir):
        self.page = page
        self.base_dir = base_dir
        self.work_dir = work_dir
        self.console = []
        self.blocked = []
        self.dialogs = []
        self.downloads = []


def watch(state):
    page = state.page

    def on_console(message):
        if message.type == "error":
            state.console.append(message.text)

    def on_page_error(error):
        state.console.append(f"{error.name}: {error.message}")

    def on_dialog(dialog):
        state.dialogs.append(dialog.message)
        dialog.accept()

    def on_download(download):
        path = state.work_dir / "downloads" / download.suggested_filename
        download.save_as(str(path))
        state.downloads.append(str(path))

    def on_route(route, request):
        if allowed(request.url, state.base_dir):
            route.continue_()
        else:
            state.blocked.append(request.url)
            route.abort()

    page.on("console", on_console)
    page.on("pageerror", on_page_error)
    page.on("dialog", on_dialog)
    page.on("download", on_download)
    page.context.route("**/*", on_route)


def pumped(state):
    state.page.wait_for_timeout(1)
    return state


def page_press(state, key):
    state.page.keyboard.press(key)
    frames(state.page)


def page_set_size(state, width, height):
    state.page.set_viewport_size({"width": width, "height": height})
    frames(state.page)


def page_screenshot(state, name):
    path = state.work_dir / "screenshots" / f"{name}.png"
    state.page.screenshot(path=str(path), full_page=True)
    return str(path)


PAGE = {
    "press": page_press,
    "set_size": page_set_size,
    "url": lambda state: state.page.url,
    "title": lambda state: state.page.title(),
    "console_errors": lambda state: list(pumped(state).console),
    "blocked_requests": lambda state: list(pumped(state).blocked),
    "dialogs": lambda state: list(pumped(state).dialogs),
    "downloads": lambda state: list(pumped(state).downloads),
    "screenshot": page_screenshot,
}

FINDERS = {
    "css": lambda loc, value, name: loc.locator(value),
    "role": lambda loc, value, name: loc.get_by_role(value, name=name, exact=True),
    "label": lambda loc, value, name: loc.get_by_label(value, exact=True),
    "text": lambda loc, value, name: loc.get_by_text(value, exact=True),
    "test_id": lambda loc, value, name: loc.get_by_test_id(value),
    "nth": lambda loc, value, name: loc.nth(value),
}

READY = {
    "action": lambda loc: loc.is_visible() and loc.is_enabled(),
    "visible": lambda loc: loc.is_visible(),
    "attached": lambda loc: True,
}


def single(loc, mode, describe):
    deadline = time.monotonic() + WAIT_SECONDS
    while True:
        n = loc.count()
        if n == 1 and READY[mode](loc):
            return
        if time.monotonic() >= deadline:
            break
        loc.page.wait_for_timeout(50)
    raise Failure(f"{n} elements match {describe}" if n > 1 else f"no element matches {describe}")


def centre(loc):
    loc.scroll_into_view_if_needed(timeout=ACTION_TIMEOUT)
    b = loc.bounding_box()
    return b["x"] + b["width"] / 2, b["y"] + b["height"] / 2


def wheel(loc, dx, dy):
    x, y = centre(loc)
    mouse = loc.page.mouse
    mouse.move(x, y)
    mouse.wheel(dx, dy)


def drag_by(loc, dx, dy):
    x, y = centre(loc)
    mouse = loc.page.mouse
    mouse.move(x, y)
    mouse.down()
    mouse.move(x + dx, y + dy, steps=10)
    mouse.up()


def box(loc):
    b = loc.bounding_box()
    return {key: round(b[key]) for key in ("x", "y", "width", "height")}


def any_visible(loc):
    return any(loc.nth(i).is_visible() for i in range(loc.count()))


ELEMENT = {
    "click": ("action", lambda loc, modifiers: loc.click(modifiers=modifiers, timeout=ACTION_TIMEOUT)),
    "dblclick": ("action", lambda loc: loc.dblclick(timeout=ACTION_TIMEOUT)),
    "hover": ("action", lambda loc: loc.hover(timeout=ACTION_TIMEOUT)),
    "fill": ("action", lambda loc, text: loc.fill(text, timeout=ACTION_TIMEOUT)),
    "press": ("action", lambda loc, key: loc.press(key, timeout=ACTION_TIMEOUT)),
    "select": ("action", lambda loc, value: loc.select_option(value=value, timeout=ACTION_TIMEOUT)),
    "check": ("action", lambda loc: loc.check(timeout=ACTION_TIMEOUT)),
    "uncheck": ("action", lambda loc: loc.uncheck(timeout=ACTION_TIMEOUT)),
    "wheel": ("action", wheel),
    "drag_by": ("action", drag_by),
    "text": ("visible", lambda loc: visible_text(loc.inner_text())),
    "value": ("visible", lambda loc: loc.input_value()),
    "checked": ("visible", lambda loc: loc.is_checked()),
    "box": ("visible", box),
    "attribute": ("attached", lambda loc, name: loc.get_attribute(name)),
    "style": ("attached", lambda loc, prop: loc.evaluate(STYLE, prop).strip()),
    "count": (None, lambda loc: loc.count()),
    "texts": (None, lambda loc: [visible_text(t) for t in loc.all_inner_texts()]),
    "visible": (None, any_visible),
}


class Helper:
    def __init__(self, work_dir):
        from playwright.sync_api import sync_playwright

        self.work_dir = work_dir
        self.playwright = sync_playwright().start()
        self.browser = self.playwright.chromium.launch()
        self.pages = []

    def op_open(self, request):
        page = self.browser.new_page(
            viewport={"width": request["width"], "height": request["height"]},
            color_scheme=request["color_scheme"],
            locale="en-US",
            timezone_id="UTC",
            device_scale_factor=1,
            reduced_motion="reduce",
            service_workers="block",
            accept_downloads=True,
        )
        state = PageState(page, request["base_dir"], self.work_dir)
        watch(state)
        page.goto(request["url"], wait_until="load")
        frames(page)
        self.pages.append(state)
        return len(self.pages) - 1

    def op_page(self, request):
        return PAGE[request["method"]](self.pages[request["page"]], *request["args"])

    def op_element(self, request):
        state = self.pages[request["page"]]
        loc = state.page
        for step in request["chain"]:
            loc = FINDERS[step["kind"]](loc, step["value"], step["name"])
        mode, call = ELEMENT[request["method"]]
        if mode is not None:
            single(loc, mode, request["describe"])
        value = call(loc, *request["args"])
        if mode == "action":
            frames(state.page)
            return None
        return value

    def op_close(self, request):
        for n, state in enumerate(self.pages, 1):
            try:
                state.page.screenshot(path=str(self.work_dir / "screenshots" / f"final-{n}.png"), full_page=True)
            except Exception:
                pass
        self.browser.close()
        self.playwright.stop()

    def serve(self):
        handlers = {
            "open": self.op_open,
            "page": self.op_page,
            "element": self.op_element,
            "close": self.op_close,
        }
        for line in sys.stdin:
            request = json.loads(line)
            try:
                reply = {"value": handlers[request["op"]](request)}
            except Exception as exc:
                reply = {"error": str(exc)}
            sys.stdout.write(json.dumps(reply) + "\n")
            sys.stdout.flush()
            if request["op"] == "close":
                break


def main(argv):
    if argv[1] == "version":
        version()
    else:
        Helper(Path(argv[2])).serve()


if __name__ == "__main__":
    main(sys.argv)
