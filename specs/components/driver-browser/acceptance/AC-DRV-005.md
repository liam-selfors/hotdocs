# AC-DRV-005

Covers: R-DRV-004
Kind: generated-test

```gherkin
Given the module loaded
When guidance() is called
Then it returns a dict whose only key is "test_author", whose value
  starts with "### The fixture's API\n\nThe fixture is `browser`.",
  holds the line "### Writing a test" followed later by the line
  "Drive pages only through the `browser` fixture. Build the page with",
  holds "drag_by(dx, dy)" and "downloads() -> list[Path]", and ends with
  "`pytest.raises(Exception, match=...)` on the message."
```
