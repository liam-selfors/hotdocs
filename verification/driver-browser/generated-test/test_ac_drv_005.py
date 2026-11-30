# hotdocs-criterion: sha256:3c5d77db9b9d00c9d75cad5be8c79513fbeb9db45d4ff250c3c558e480ccab47
import driver_browser


START = "Drive pages only through the `browser` fixture."
END = "`pytest.raises(Exception, match=...)` on the message."


def test_guidance_returns_only_test_author_key_with_expected_bounds():
    result = driver_browser.guidance()

    assert isinstance(result, dict)
    assert list(result.keys()) == ["test_author"]

    text = result["test_author"]
    assert isinstance(text, str)
    assert text.startswith(START), repr(text[:120])
    assert text.endswith(END), repr(text[-120:])


def test_guidance_text_is_stripped():
    text = driver_browser.guidance()["test_author"]
    assert text == text.strip()


def test_guidance_is_stable_across_calls():
    first = driver_browser.guidance()
    second = driver_browser.guidance()
    assert first == second