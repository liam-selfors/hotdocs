# R-REVIEW-004

**R-REVIEW-004** — With a `model`, `check` MUST make one `complete` call
  per criterion whose prompt holds that criterion's bundle fields, its
  `criterion_id` and its file's full text among them, and nothing from
  any other criterion, no other criterion's id either, and asks the model, as that test's
  author, to reply with one JSON object:

  ```
  {"writable": <bool>,
   "gaps": [{"kind": "guess" | "unstated_behavior" | "contradiction", "missing": "<text>",
             "proposed_text": "<text>", "target_file": "<path>"}]}
  ```

  The prompt MUST also hold these two sentences, each exactly and on
  one line (`D361`, `D430`):

  ```
  The pipeline fixes the test framework (pytest), the test file's name and location, and how the test reaches the component's code: never report any of these as a gap.
  A gap of kind "contradiction" is a criterion that no implementation conforming to the requirement and interface you see can pass as written.
  ```

  The reply's JSON is the text from its first `{` to its last `}`. A
  parsed object sets `writable[<criterion_id>]` and adds each gap, with
  `criterion_id` set, to `gaps`; a gap whose `kind` is none of the three
  allowed values is dropped. A reply that does not parse or lacks a bool
  `writable` sets `writable[<criterion_id>]` to `None` and adds one
  finding of kind `model_unparseable` whose `token` is `""` and whose
  `message` is `reply was not the JSON object asked for`. A
  `model_call_error` is not a reply (`R-REVIEW-010`). Without a `model`, every `writable` value is `None`,
  `gaps` is empty, no `complete` call is made and `degraded` is `true`.
  With one, `degraded` is `false`, whatever the replies were.
