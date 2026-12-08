# AC-KDS-011

Covers: R-KDS-008
Kind: generated-test

```gherkin
Given testing.md's k.schema.json and two.schema.json, and list.json
  holding the one line [1]
When strength_sites is called on each
Then k.schema.json gives exactly, each a dict with the one key
  "description", the descriptions "/: type widened to null",
  "/: minItems removed", "/: items removed",
  "/items: anyOf option 0 removed", "/items: anyOf option 1 removed",
  "/items: anyOf option 2 removed",
  "/items/anyOf/0: type loses integer",
  "/items/anyOf/0: maximum removed", "/items/anyOf/0: pattern removed",
  "/items/anyOf/1: const removed" and "/items/anyOf/2: enum removed",
  in that order
And two.schema.json gives exactly
  [{"description": "/: anyOf option 0 removed"},
   {"description": "/: anyOf option 1 removed"},
   {"description": "/anyOf/0: type widened to null"}],
  and list.json gives []
```
