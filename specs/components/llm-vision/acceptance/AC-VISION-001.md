# AC-VISION-001

Covers: R-VISION-001
Kind: generated-test

```gherkin
Given testing.md's png helper, a.png written with it, b.txt holding
  "hello", big.png holding the PNG signature followed by 5000000 zero
  bytes, and a backend callable that records its calls
When complete_with_images("p", images, "anthropic:m", backend=<it>) is
  called with images [], then nine copies of a.png, then [a.png,
  <tmp_path>/gone.png], then [b.txt], then [big.png]
Then the model_call_error messages are, in order, "no images",
  "at most 8 images, got 9", "no such image: <tmp_path>/gone.png",
  "not a PNG: <tmp_path>/b.txt" and
  "image too large: <tmp_path>/big.png (5000008 bytes, at most 5000000)",
  each with category "invalid_request", text None and backend None, and
  the backend was never called
```
