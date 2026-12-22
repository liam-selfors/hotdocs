# R-TRACK-021

**R-TRACK-021** — `main` MUST never take an option for a flag's value
  (`D442`). For every flag that takes a value, given without `=`, a next
  argument that starts with `--` is not its value; the flag then has no
  value, a usage error naming the flag, as when it is the last argument.
  A `--model` value that is blank or starts with `-`, in either form, is
  a usage error: `--model needs a model id, not <repr(value)>`. No
  usage error calls `check_readiness` or `last_requirement_failures`.
