# hotdocs-criterion: sha256:f788aecef8fefd9a41f0c62993d5aa63e85150c26c27817e652f64a0f3a0f7a8
"""AC-DRV-005: guidance() returns {"test_author": <text>} with the pinned start and end."""

import driver_browser


def test_ac_drv_005_guidance_returns_only_test_author_text():
    result = driver_browser.guidance()

    assert isinstance(result, dict)
    assert list(result.keys()) == ["test_author"]

    text = result["test_author"]
    assert isinstance(text, str)
    assert text.startswith("Drive pages only through the `browser` fixture.")
    assert text.endswith("`pytest.raises(Exception, match=...)` on the message.")


def test_ac_drv_005_guidance_text_is_stripped():
    text = driver_browser.guidance()["test_author"]
    assert text == text.strip()