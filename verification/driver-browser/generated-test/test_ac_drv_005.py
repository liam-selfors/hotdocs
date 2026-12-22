# hotdocs-criterion: sha256:72e0b8b847bf7173ce13c44af3e221f33e20ea230623cce6c18bd00dd1fd46ce
"""AC-DRV-005: guidance() returns {"test_author": <the Test author guidance body>}."""

import driver_browser


def test_guidance_returns_only_test_author_key():
    result = driver_browser.guidance()
    assert isinstance(result, dict)
    assert list(result.keys()) == ["test_author"]
    assert isinstance(result["test_author"], str)


def test_guidance_text_starts_with_fixture_api_heading():
    text = driver_browser.guidance()["test_author"]
    assert text.startswith("### The fixture's API\n\nThe fixture is `browser`.")


def test_guidance_text_has_writing_a_test_then_drive_pages_line():
    text = driver_browser.guidance()["test_author"]
    lines = text.split("\n")
    heading = "### Writing a test"
    later = "Drive pages only through the `browser` fixture. Build the page with"
    assert heading in lines
    heading_index = lines.index(heading)
    assert later in lines[heading_index + 1:]


def test_guidance_text_holds_drag_by_and_downloads():
    text = driver_browser.guidance()["test_author"]
    assert "drag_by(dx, dy)" in text
    assert "downloads() -> list[Path]" in text


def test_guidance_text_ends_with_pytest_raises_sentence():
    text = driver_browser.guidance()["test_author"]
    assert text.endswith("`pytest.raises(Exception, match=...)` on the message.")


def test_guidance_text_is_stripped():
    text = driver_browser.guidance()["test_author"]
    assert text == text.strip()