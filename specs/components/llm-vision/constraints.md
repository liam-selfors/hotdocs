- **Standard library only.** HTTP through `urllib.request`, the command
  through `subprocess`; nothing outside Python's standard library.
- **Never raises** for a failed call: every failure is a
  `model_call_error`, except `llm-endpoint`'s `ModelResolutionError`.
