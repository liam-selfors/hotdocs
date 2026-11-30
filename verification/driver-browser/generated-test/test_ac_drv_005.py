# hotdocs-criterion: sha256:f27b3e7b25f4b2205e05357e3fc0b0015e80ea8e26ee400d67d0a84413ca28b5
import driver_browser


def test_ac_drv_005_guidance_returns_test_author_text():
    result = driver_browser.guidance()

    assert isinstance(result, dict)
    assert list(result.keys()) == ["test_author"]

    text = result["test_author"]
    assert isinstance(text, str)

    assert text.startswith("### The fixture's API\n\nThe fixture is `browser`.")

    lines = text.split("\n")
    heading = "### Writing a test"
    follow = "Drive pages only through the `browser` fixture. Build the page with"
    assert heading in lines
    heading_index = lines.index(heading)
    assert follow in lines[heading_index + 1:]

    assert "drag_by(dx, dy)" in text
    assert "downloads() -> list[Path]" in text

    assert text.endswith("`pytest.raises(Exception, match=...)` on the message.")