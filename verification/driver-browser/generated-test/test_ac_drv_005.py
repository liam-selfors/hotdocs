# hotdocs-criterion: sha256:37c1fba83a263ad391ec25abf85c18adb1979508e499e021c01df763f6677532
"""AC-DRV-005: guidance() returns {"test_author": <text>} with the
documented start and end of the test author guidance text."""

import driver_browser


START = "Drive pages only through the `browser` fixture."
END = "`pytest.raises(Exception, match=...)` on the message."


def test_guidance_returns_only_test_author_key():
    result = driver_browser.guidance()

    assert isinstance(result, dict)
    assert list(result.keys()) == ["test_author"]


def test_guidance_text_starts_and_ends_as_documented():
    result = driver_browser.guidance()
    text = result["test_author"]

    assert isinstance(text, str)
    assert text.startswith(START), text[:200]
    assert text.endswith(END), text[-200:]


def test_guidance_text_is_stripped():
    text = driver_browser.guidance()["test_author"]

    assert text == text.strip()