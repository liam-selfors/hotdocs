"""Helper process of the `browser` test driver. Run only by the driver's own
environment interpreter; it alone imports Playwright. Exchanges one JSON object
per line on its standard input and output."""

import json
import re
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import url2pathname

LOOPBACK = {"127.0.0.1", "localhost", "::1"}
WAIT = 5.0
FRAMES = "() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(() => r())))"
STYLE = "(e, p) => getComputedStyle(e).getPropertyValue(p)"


class DriverFailure(Exception):
    pass


def visible_text(raw):
    lines = (re.sub(r"[ \t]+", " ", line).strip() for line in raw.split("\n"))
    return "\n".join(line for line in lines if line)


def settle(page):
    page.evaluate(FRAMES)


def allowed(url, folder):
    parts = urlsplit(url)
    if parts.scheme in ("data", "blob"):
        return True
    if parts.scheme == "http":
        return parts.hostname in LOOPBACK
    if parts.scheme == "file" and folder is not None:
        path = Path(url2pathname(parts.path)).resolve()
        return path.is_relative_to(Path(folder))
    return False


def watch(context, page, folder, work):
    record = {"page": page, "console": [], "blocked": [], "dialogs": [], "downloads": []}

    def on_route(route):
        url = route.request.url
        if allowed(url, folder):
            route.continue_()
        else:
            record["blocked"].append(url)
            route.abort()

    def on_console(message):
        if message.type == "error":
            record["console"].append(message.text)

    def on_page_error(error):
        record["console"].append(f"{error.name}: {error.message}")

    def on_dialog(dialog):
        record["dialogs"].append(dialog.message)
        dialog.accept()

    def on_download(download):
        target = work / "downloads" / download.suggested_filename
        target.parent.mkdir(parents=True, exist_ok=True)
        download.save_as(str(target))
        record["downloads"].append(str(target))

    context.route("**/*", on_route)
    page.on("console", on_console)
    page.on("pageerror", on_page_error)
    page.on("dialog", on_dialog)
    page.on("download", on_download)
    return record


STEPS = {
    "css": lambda base, step: base.locator(step["value"]),
    "role": lambda base, step: base.get_by_role(step["value"], name=step["name"], exact=True),
    "label": lambda base, step: base.get_by_label(step["value"], exact=True),
    "text": lambda base, step: base.get_by_text(step["value"], exact=True),
    "test_id": lambda base, step: base.get_by_test_id(step["value"]),
    "nth": lambda base, step: base.nth(step["value"]),
}


def locate(page, steps):
    locator = page
    for step in steps:
        locator = STEPS[step["kind"]](locator, step)
    return locator


def single(page, locator, selector, ready):
    deadline = time.monotonic() + WAIT
    while True:
        n = locator.count()
        if n == 1 and ready(locator):
            return locator
        if time.monotonic() >= deadline:
            break
        page.wait_for_timeout(50)
    if n > 1:
        raise DriverFailure(f"{n} elements match {selector}")
    raise DriverFailure(f"no element matches {selector}")


def centre(locator):
    box = locator.bounding_box()
    return box["x"] + box["width"] / 2, box["y"] + box["height"] / 2


def wheel(locator, dx, dy):
    x, y = centre(locator)
    locator.page.mouse.move(x, y)
    locator.page.mouse.wheel(dx, dy)


def drag_by(locator, dx, dy):
    x, y = centre(locator)
    mouse = locator.page.mouse
    mouse.move(x, y)
    mouse.down()
    mouse.move(x + dx, y + dy, steps=10)
    mouse.up()


def box(locator):
    found = locator.bounding_box()
    return {key: round(found[key]) for key in ("x", "y", "width", "height")}


ACTION = (lambda locator: locator.is_visible() and locator.is_enabled(), True)
SHOWN = (lambda locator: locator.is_visible(), False)
ATTACHED = (lambda locator: True, False)

ONE = {
    "click": (ACTION, lambda locator, modifiers: locator.click(modifiers=modifiers)),
    "dblclick": (ACTION, lambda locator: locator.dblclick()),
    "hover": (ACTION, lambda locator: locator.hover()),
    "fill": (ACTION, lambda locator, text: locator.fill(text)),
    "press": (ACTION, lambda locator, key: locator.press(key)),
    "select": (ACTION, lambda locator, value: locator.select_option(value=value)),
    "check": (ACTION, lambda locator: locator.check()),
    "uncheck": (ACTION, lambda locator: locator.uncheck()),
    "wheel": (ACTION, wheel),
    "drag_by": (ACTION, drag_by),
    "text": (SHOWN, lambda locator: visible_text(locator.inner_text())),
    "value": (SHOWN, lambda locator: locator.input_value()),
    "checked": (SHOWN, lambda locator: locator.is_checked()),
    "box": (SHOWN, box),
    "attribute": (ATTACHED, lambda locator, name: locator.get_attribute(name)),
    "style": (ATTACHED, lambda locator, prop: locator.evaluate(STYLE, prop).strip()),
}

ALL = {
    "count": lambda locator: locator.count(),
    "texts": lambda locator: [visible_text(text) for text in locator.all_inner_texts()],
    "visible": lambda locator: any(locator.nth(i).is_visible() for i in range(locator.count())),
}


def page_press(record, key):
    record["page"].keyboard.press(key)
    settle(record["page"])


def page_set_size(record, width, height):
    record["page"].set_viewport_size({"width": width, "height": height})
    settle(record["page"])


class Server:
    def __init__(self, browser, work_dir):
        self.browser = browser
        self.work = Path(work_dir)
        self.pages = []
        self.page_ops = {
            "press": page_press,
            "set_size": page_set_size,
            "url": lambda record: record["page"].url,
            "title": lambda record: record["page"].title(),
            "console_errors": lambda record: list(record["console"]),
            "blocked_requests": lambda record: list(record["blocked"]),
            "dialogs": lambda record: list(record["dialogs"]),
            "downloads": lambda record: list(record["downloads"]),
            "screenshot": lambda record, name: self.shoot(record["page"], f"{name}.png"),
        }

    def shoot(self, page, filename):
        path = self.work / "screenshots" / filename
        page.screenshot(path=str(path), full_page=True)
        return str(path)

    def open(self, request):
        context = self.browser.new_context(
            viewport={"width": request["width"], "height": request["height"]},
            locale="en-US",
            timezone_id="UTC",
            device_scale_factor=1,
            reduced_motion="reduce",
            color_scheme=request["color_scheme"],
            service_workers="block",
            accept_downloads=True,
        )
        context.set_default_timeout(0)
        context.set_default_navigation_timeout(0)
        page = context.new_page()
        record = watch(context, page, request["dir"], self.work)
        self.pages.append(record)
        page.goto(request["url"], wait_until="load")
        settle(page)
        return len(self.pages) - 1

    def page(self, request):
        record = self.pages[request["page"]]
        return self.page_ops[request["method"]](record, *request["args"])

    def one(self, request):
        page = self.pages[request["page"]]["page"]
        (ready, after), action = ONE[request["method"]]
        locator = single(page, locate(page, request["steps"]), request["selector"], ready)
        value = action(locator, *request["args"])
        if after:
            settle(page)
        return value

    def all(self, request):
        page = self.pages[request["page"]]["page"]
        return ALL[request["method"]](locate(page, request["steps"]), *request["args"])

    def close(self, request):
        for n, record in enumerate(self.pages, 1):
            try:
                self.shoot(record["page"], f"final-{n}.png")
            except Exception:
                pass


def serve(work_dir):
    from playwright.sync_api import sync_playwright

    out = sys.stdout
    sys.stdout = sys.stderr
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        server = Server(browser, work_dir)
        for line in sys.stdin:
            request = json.loads(line)
            try:
                reply = {"ok": True, "value": getattr(server, request["op"])(request)}
            except Exception as exc:
                reply = {"ok": False, "error": str(exc)}
            out.write(json.dumps(reply) + "\n")
            out.flush()
            if request["op"] == "close":
                break
        browser.close()


def version():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        print(browser.version)
        browser.close()


MODES = {"serve": serve, "version": version}

if __name__ == "__main__":
    MODES[sys.argv[1]](*sys.argv[2:])
