# R-CLI-008

**R-CLI-008** — When `run` is called from the main thread, then from
  before it dispatches a row until it returns, SIGTERM and SIGHUP (each
  only where `signal` defines it) MUST be handled: the first such signal
  sets both to `signal.SIG_IGN` and raises `SystemExit(128 + <signal
  number>)` in the main thread, so every `finally` on the way out runs
  and the process exits with that code (`D467`). `run` MUST restore
  both previous handlers before it returns or raises. Called from any
  other thread, `run` MUST leave signal handling alone.
