"""Helper process for the `browser` driver: runs Playwright, reading one
JSON request per line on stdin and writing one JSON reply per line on
stdout. Started by driver_browser with the environment's interpreter."""

import json
import re
import sys
import time
from pathlib import Path
from urllib.parse import unquote, urlsplit

LOOPBACK_HOSTS = ("127.0.0.1", "localhost", "::1")
WAIT_SECONDS = 5
FRAMES_JS = (
    "() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(() => r())))"
)
STYLE_JS = "(e, p) => getComputedStyle(e).getPropertyValue(p)"


class Refusal(Exception):
    pass


def visible_text(raw):
    lines = (re.sub(r"[ \t]+", " ", line).strip() for line in raw.split("\n"))
    return "\n".join(line for line in lines if line)


def allowed(url, directory):
    parts = urlsplit(url)
    if parts.scheme in ("data", "blob"):
        return True
    if parts.scheme == "http":
        return parts.hostname in LOOPBACK_HOSTS
    if parts.scheme == "file" and directory is not None:
        return Path(unquote(parts.path)).is_relative_to(directory)
    return False


def frames(page):
    page.evaluate(FRAMES_JS)


def centre(el):
    b = el.bounding_box()
    return b["x"] + b["width"] / 2, b["y"] + b["height"] / 2


def _wheel(page, el, dx, dy):
    x, y = centre(el)
    page.mouse.move(x, y)
    page.mouse.wheel(dx, dy)


def _drag_by(page, el, dx, dy):
    x, y = centre(el)
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + dx, y + dy, steps=10)
    page.mouse.up()


ACTIONS = {
    "click": lambda page, el, modifiers: el.click(modifiers=modifiers),
    "dblclick": lambda page, el: el.dblclick(),
    "hover": lambda page, el: el.hover(),
    "fill": lambda page, el, text: el.fill(text),
    "press": lambda page, el, key: el.press(key),
    "select": lambda page, el, value: el.select_option(value=value),
    "check": lambda page, el: el.check(),
    "uncheck": lambda page, el: el.uncheck(),
    "wheel": _wheel,
    "drag_by": _drag_by,
}

VISIBLE_READS = {
    "text": lambda el: visible_text(el.inner_text()),
    "value": lambda el: el.input_value(),
    "checked": lambda el: el.is_checked(),
    "box": lambda el: {
        k: round(v) for k, v in el.bounding_box().items() if k in ("x", "y", "width", "height")
    },
}

ATTACHED_READS = {
    "attribute": lambda el, name: el.get_attribute(name),
    "style": lambda el, prop: el.evaluate(STYLE_JS, prop).strip(),
}

ALL_READS = {
    "count": lambda loc: loc.count(),
    "texts": lambda loc: [visible_text(t) for t in loc.all_inner_texts()],
    "visible": lambda loc: any(loc.nth(i).is_visible() for i in range(loc.count())),
}


def by(base, step):
    kind, value = step["kind"], step["value"]
    if kind == "css":
        return base.locator(value)
    if kind == "role":
        return base.get_by_role(value, name=step["name"], exact=True)
    if kind == "label":
        return base.get_by_label(value, exact=True)
    if kind == "text":
        return base.get_by_text(value, exact=True)
    return base.get_by_test_id(value)


def wait_one(page, loc, desc, need):
    deadline = time.monotonic() + WAIT_SECONDS
    while True:
        n = loc.count()
        ready = n == 1 and (
            need == "attached"
            or (loc.is_visible() and (need != "action" or loc.is_enabled()))
        )
        if ready:
            return loc
        if time.monotonic() >= deadline:
            break
        page.wait_for_timeout(50)
    if n > 1:
        raise Refusal(f"{n} elements match {desc}")
    raise Refusal(f"no element matches {desc}")


class PageState:
    def __init__(self, page):
        self.page = page
        self.errors = []
        self.blocked = []
        self.dialogs = []
        self.pending = []
        self.saved = []


class Driver:
    def __init__(self, browser, work_dir):
        self.browser = browser
        self.work_dir = work_dir
        self.pages = []

    def handle(self, req):
        return getattr(self, "op_" + req["op"])(req)

    def shot(self, page, name):
        path = self.work_dir / "screenshots" / f"{name}.png"
        path.parent.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(path), full_page=True)
        return str(path)

    def op_open(self, req):
        context = self.browser.new_context(
            viewport={"width": req["width"], "height": req["height"]},
            color_scheme=req["color_scheme"],
            locale="en-US",
            timezone_id="UTC",
            device_scale_factor=1,
            reduced_motion="reduce",
            service_workers="block",
            accept_downloads=True,
        )
        directory = Path(req["dir"]) if req["dir"] is not None else None
        page = context.new_page()
        state = PageState(page)

        def on_route(route):
            url = route.request.url
            if allowed(url, directory):
                route.continue_()
            else:
                state.blocked.append(url)
                route.abort()

        def on_console(message):
            if message.type == "error":
                state.errors.append(message.text)

        def on_page_error(error):
            state.errors.append(f"{error.name}: {error.message}")

        def on_dialog(dialog):
            state.dialogs.append(dialog.message)
            dialog.accept()

        def on_download(download):
            state.pending.append(download)

        context.route("**/*", on_route)
        page.on("console", on_console)
        page.on("pageerror", on_page_error)
        page.on("dialog", on_dialog)
        page.on("download", on_download)
        page.goto(req["url"], wait_until="load")
        frames(page)
        self.pages.append(state)
        return len(self.pages) - 1

    def op_press(self, req):
        page = self.pages[req["page"]].page
        page.keyboard.press(req["key"])
        frames(page)

    def op_set_size(self, req):
        page = self.pages[req["page"]].page
        page.set_viewport_size({"width": req["width"], "height": req["height"]})
        frames(page)

    def op_url(self, req):
        return self.pages[req["page"]].page.url

    def op_title(self, req):
        return self.pages[req["page"]].page.title()

    def op_console_errors(self, req):
        return list(self.pages[req["page"]].errors)

    def op_blocked_requests(self, req):
        return list(self.pages[req["page"]].blocked)

    def op_dialogs(self, req):
        return list(self.pages[req["page"]].dialogs)

    def op_downloads(self, req):
        state = self.pages[req["page"]]
        while state.pending:
            download = state.pending.pop(0)
            target = self.work_dir / "downloads" / download.suggested_filename
            target.parent.mkdir(parents=True, exist_ok=True)
            download.save_as(str(target))
            state.saved.append(str(target))
        return list(state.saved)

    def op_screenshot(self, req):
        return self.shot(self.pages[req["page"]].page, req["name"])

    def op_element(self, req):
        state = self.pages[req["page"]]
        page = state.page
        loc = page
        for step in req["steps"]:
            loc = loc.nth(step["nth"]) if "nth" in step else by(loc, step)
        method, args, desc = req["method"], req["args"], req["desc"]
        if method in ACTIONS:
            el = wait_one(page, loc, desc, "action")
            ACTIONS[method](page, el, *args)
            frames(page)
            return None
        if method in VISIBLE_READS:
            return VISIBLE_READS[method](wait_one(page, loc, desc, "visible"))
        if method in ATTACHED_READS:
            return ATTACHED_READS[method](wait_one(page, loc, desc, "attached"), *args)
        return ALL_READS[method](loc)

    def op_close(self, req):
        for n, state in enumerate(self.pages, 1):
            try:
                self.shot(state.page, f"final-{n}")
            except Exception:
                pass
        self.browser.close()


def main():
    from playwright.sync_api import sync_playwright

    if sys.argv[1] == "--chromium-version":
        with sync_playwright() as p:
            browser = p.chromium.launch()
            print(browser.version)
            browser.close()
        return

    out = sys.stdout
    sys.stdout = sys.stderr
    playwright = sync_playwright().start()
    driver = Driver(playwright.chromium.launch(), Path(sys.argv[1]))
    for line in sys.stdin:
        req = json.loads(line)
        try:
            reply = {"ok": True, "value": driver.handle(req)}
        except Exception as exc:
            reply = {"ok": False, "error": str(exc)}
        out.write(json.dumps(reply) + "\n")
        out.flush()
        if req["op"] == "close":
            break
    playwright.stop()


if __name__ == "__main__":
    main()
