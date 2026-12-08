# hotdocs-criterion: sha256:e80d4b43fe2403dfeec461694371c8e1618afe48a0ee0c06ca7814c94f47b942
import kind_container_policy


GENERATOR_TEXT = "\n".join([
    "Write one option per line, exactly as the interface lists them, in",
    "Layout's spelling, with no comments and no option the interface does",
    "not list.",
])

TEST_AUTHOR_TEXT = "\n".join([
    "Call the policy only through the `asset_runner` fixture:",
    '`probe = asset_runner("<declared path>")("probe", [])`, then compare',
    "`probe` with one exact expected dict, every key Running criteria lists,",
    "written out in the test, `uid` as `os.getuid()`: each option the interface names moves exactly",
    "one key (`--memory=512m` makes `memory_max` 536870912, `--cpus=1` makes",
    '`cpu_max` `"100000 100000"`). Never read the policy file\'s lines and',
    "never start `podman` or `docker` yourself. A run takes about a second:",
    "call the probe once per test.",
])


def test_ac_kcp_012_guidance_returns_exact_texts_as_new_dicts():
    first = kind_container_policy.guidance()
    second = kind_container_policy.guidance()

    expected = {"generator": GENERATOR_TEXT, "test_author": TEST_AUTHOR_TEXT}

    assert isinstance(first, dict)
    assert isinstance(second, dict)
    assert first == expected
    assert second == expected
    assert set(first.keys()) == {"generator", "test_author"}

    first["generator"] = "changed"

    assert second["generator"] == GENERATOR_TEXT
    assert second == expected

    third = kind_container_policy.guidance()
    assert third == expected