"""Playwright side of the `browser` test driver.

Run by the adapter with the driver environment's interpreter:

    python driver_browser_helper.py <work_dir>   # one JSON request per stdin line
    python driver_browser_helper.py --version    # prints Chromium's version
"""

import json
import os
import re
import sys
import time
from pathlib import Path
from urllib.parse import unquote, urlsplit

from playwright.sync_api import sync_playwright

LOOPBACK = {"127.0.0.1", "localhost", "::1"}
FRAMES = (
    "() => new Promise(resolve => requestAnimationFrame("
    "() => requestAnimationFrame(() => resolve(null))))"
)
STYLE = "(el, p) => getComputedStyle(el).getPropertyValue(p)"


def visible_text(raw):
    lines = (re.sub(r"[ \t]+", " ", line).strip() for line in raw.split("\n"))
    return "\n".join(line for line in lines if line)


def allowed(url, base):
    parts = urlsplit(url)
    if parts.scheme in ("data", "blob"):
        return True
    if parts.scheme == "http":
        return parts.hostname in LOOPBACK
    if parts.scheme == "file" and base is not None:
        path = os.path.realpath(unquote(parts.path))
        return path == base or path.startswith(os.path.join(base, ""))
    return False


def settle(page):
    try:
        page.evaluate(FRAMES)
    except Exception:
        page.wait_for_load_state("load")
        page.evaluate(FRAMES)


def resolve(page, loc, desc, need):
    deadline = time.monotonic() + 5
    while True:
        n = loc.count()
        if n == 1 and (
            need == "attached"
            or (loc.is_visible() and (need == "read" or loc.is_enabled(timeout=1000)))
        ):
            return loc
        if time.monotonic() >= deadline:
            if n > 1:
                raise Exception(f"{n} elements match {desc}")
            raise Exception(f"no element matches {desc}")
        page.wait_for_timeout(50)


def locate(page, chain):
    loc = page
    for step in chain:
        if "nth" in step:
            loc = loc.nth(step["nth"])
            continue
        kind, value = step["kind"], step["value"]
        if kind == "css":
            loc = loc.locator(value)
        elif kind == "role":
            loc = loc.get_by_role(value, name=step["name"], exact=True)
        elif kind == "label":
            loc = loc.get_by_label(value, exact=True)
        elif kind == "text":
            loc = loc.get_by_text(value, exact=True)
        else:
            loc = loc.get_by_test_id(value)
    return loc


def centre(one):
    one.scroll_into_view_if_needed(timeout=5000)
    box = one.bounding_box()
    return box["x"] + box["width"] / 2, box["y"] + box["height"] / 2


def act(page, one, method, args):
    if method == "click":
        one.click(modifiers=args["modifiers"], timeout=5000)
    elif method == "dblclick":
        one.dblclick(timeout=5000)
    elif method == "hover":
        one.hover(timeout=5000)
    elif method == "fill":
        one.fill(args["text"], timeout=5000)
    elif method == "press":
        one.press(args["key"], timeout=5000)
    elif method == "select":
        one.select_option(value=args["value"], timeout=5000)
    elif method == "check":
        one.check(timeout=5000)
    elif method == "uncheck":
        one.uncheck(timeout=5000)
    elif method == "wheel":
        x, y = centre(one)
        page.mouse.move(x, y)
        page.mouse.wheel(args["dx"], args["dy"])
    else:
        x, y = centre(one)
        page.mouse.move(x, y)
        page.mouse.down()
        page.mouse.move(x + args["dx"], y + args["dy"], steps=10)
        page.mouse.up()


def read(one, method):
    if method == "text":
        return visible_text(one.inner_text(timeout=5000))
    if method == "value":
        return one.input_value(timeout=5000)
    if method == "checked":
        return one.is_checked(timeout=5000)
    box = one.bounding_box(timeout=5000)
    return {key: round(box[key]) for key in ("x", "y", "width", "height")}


class Driver:
    def __init__(self, pw, work_dir):
        self.work_dir = work_dir
        self.browser = pw.chromium.launch(headless=True)
        self.context = self.browser.new_context(
            locale="en-US",
            timezone_id="UTC",
            device_scale_factor=1,
            reduced_motion="reduce",
            service_workers="block",
            accept_downloads=True,
        )
        self.pages = []

    def handle(self, request):
        op = request.pop("op")
        return getattr(self, "op_" + op)(**request)

    def op_open(self, url, base, width, height, color_scheme):
        page = self.context.new_page()
        record = {
            "page": page,
            "errors": [],
            "blocked": [],
            "dialogs": [],
            "downloads": [],
            "saved": [],
        }

        def on_console(message):
            if message.type == "error":
                record["errors"].append(message.text)

        def on_pageerror(error):
            record["errors"].append(f"{error.name}: {error.message}")

        def on_dialog(dialog):
            record["dialogs"].append(dialog.message)
            dialog.accept()

        def on_download(download):
            record["downloads"].append(download)

        def on_route(route):
            request_url = route.request.url
            if allowed(request_url, base):
                route.continue_()
            else:
                record["blocked"].append(request_url)
                route.abort()

        page.on("console", on_console)
        page.on("pageerror", on_pageerror)
        page.on("dialog", on_dialog)
        page.on("download", on_download)
        page.route("**/*", on_route)
        page.set_viewport_size({"width": width, "height": height})
        page.emulate_media(color_scheme=color_scheme, reduced_motion="reduce")
        self.pages.append(record)
        page.goto(url, wait_until="load")
        settle(page)
        return len(self.pages) - 1

    def op_press(self, page, key):
        p = self.pages[page]["page"]
        p.keyboard.press(key)
        settle(p)

    def op_set_size(self, page, width, height):
        p = self.pages[page]["page"]
        p.set_viewport_size({"width": width, "height": height})
        settle(p)

    def op_url(self, page):
        return self.pages[page]["page"].url

    def op_title(self, page):
        return self.pages[page]["page"].title()

    def _list(self, page, key):
        record = self.pages[page]
        record["page"].wait_for_timeout(0)
        return list(record[key])

    def op_console_errors(self, page):
        return self._list(page, "errors")

    def op_blocked_requests(self, page):
        return self._list(page, "blocked")

    def op_dialogs(self, page):
        return self._list(page, "dialogs")

    def op_downloads(self, page):
        record = self.pages[page]
        record["page"].wait_for_timeout(0)
        folder = self.work_dir / "downloads"
        for download in record["downloads"][len(record["saved"]):]:
            folder.mkdir(parents=True, exist_ok=True)
            target = folder / download.suggested_filename
            download.save_as(str(target))
            record["saved"].append(str(target))
        return list(record["saved"])

    def _screenshot(self, p, name):
        path = self.work_dir / "screenshots" / f"{name}.png"
        path.parent.mkdir(parents=True, exist_ok=True)
        p.screenshot(path=str(path), full_page=True)
        return str(path)

    def op_screenshot(self, page, name):
        return self._screenshot(self.pages[page]["page"], name)

    def op_element(self, page, chain, desc, method, args):
        p = self.pages[page]["page"]
        loc = locate(p, chain)
        if method == "count":
            return loc.count()
        if method == "texts":
            return [visible_text(text) for text in loc.all_inner_texts()]
        if method == "visible":
            return any(loc.nth(i).is_visible() for i in range(loc.count()))
        if method == "attribute":
            one = resolve(p, loc, desc, "attached")
            return one.get_attribute(args["name"], timeout=5000)
        if method == "style":
            one = resolve(p, loc, desc, "attached")
            return one.evaluate(STYLE, args["property"]).strip()
        if method in ("text", "value", "checked", "box"):
            return read(resolve(p, loc, desc, "read"), method)
        act(p, resolve(p, loc, desc, "action"), method, args)
        settle(p)
        return None

    def op_close(self):
        for n, record in enumerate(self.pages, 1):
            try:
                self._screenshot(record["page"], f"final-{n}")
            except Exception:
                pass
        self.browser.close()


def main():
    if sys.argv[1] == "--version":
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            print(browser.version)
            browser.close()
        return
    with sync_playwright() as pw:
        driver = Driver(pw, Path(sys.argv[1]))
        for line in sys.stdin:
            request = json.loads(line)
            op = request["op"]
            try:
                reply = {"value": driver.handle(request)}
            except Exception as exc:
                reply = {"error": str(exc)}
            sys.stdout.write(json.dumps(reply) + "\n")
            sys.stdout.flush()
            if op == "close":
                break


if __name__ == "__main__":
    main()
