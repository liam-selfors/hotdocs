"""The one stylesheet every page hotdocs writes inlines."""

from pathlib import Path


def stylesheet() -> str:
    return (Path(__file__).parent / "static" / "style.css").read_bytes().decode("utf-8")


def style_element() -> str:
    return "<style>\n" + stylesheet() + "</style>"
