"""The one stylesheet every hotdocs page inlines, and its <style> element."""

from pathlib import Path


def stylesheet() -> str:
    return (Path(__file__).parent / "static" / "style.css").read_bytes().decode("utf-8")


def style_element() -> str:
    return "<style>\n" + stylesheet() + "</style>"
