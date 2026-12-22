# R-TRACK-017

**R-TRACK-017** — A non-sealed component whose `check_provenance` is a
  miss MUST add exactly one `not_ready_reasons` entry that gives the
  miss's `reason` (`D412`):

  - when `reason` is `environment differs`:
    `<id>: environment differs (<changes>) — hotdocs generate <id> re-verifies the committed code`,
    `<changes>` being the result's `environment_changes` joined by `; `.
    When it holds more than five entries, `<changes>` is the first five
    joined by `; `, then `; and <n> more`, `<n>` the count left out.
    When it is empty or missing, `<changes>` is `no details`;
  - when `reason` is `environment unavailable`:
    `<id>: environment unavailable (<environment_error>) — the record was not compared; run hotdocs verify again once the environment works`,
    the text `unknown error` standing in for a missing or `null`
    `environment_error` (`D448`);
  - any other reason:
    `<id>: no provenance for current spec state (<reason>) — run hotdocs generate <id>`.

  The dash is U+2014 with one space on each side. A result whose
  `reason` is missing or `null` gives `(unknown reason)` in its place.
