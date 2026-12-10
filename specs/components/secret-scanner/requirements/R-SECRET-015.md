# R-SECRET-015

**R-SECRET-015** — A `Hex High Entropy String` finding in a file under
  `verification/` whose matched value is exactly 40 or exactly 64
  hexadecimal digits, the length of a SHA-1 or SHA-256 digest, MUST be
  listed in `digests`, as `{rule_id, file, line}`, and not in `matches`,
  so it never sets `flagged` (`D424`). The allowlist is applied first: a
  finding it suppresses is in `allowed` only. Any other finding, and any
  such value outside `verification/`, is a match as before.
