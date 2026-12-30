# R-AUTHOR-029

**R-AUTHOR-029** — `main` MUST behave as `interface/cli.md` and
  `specs/architecture/test-author-output.md`'s CLI section say: its
  usage errors, defaults, single output line and exit codes (`D343`).
  When several usage errors apply it reports the first of: an unknown
  argument or a flag without its value, the number of positional
  arguments, a missing `--model`, a wrong `--format`, a wrong `--seed`.
