# R-GEN-011

**R-GEN-011** — This component MUST NOT retry an `llm-endpoint` call or
  loop over attempts itself: whatever error a call returns, a timeout
  included, is the result's `model_call_error`, after that one call,
  and nothing is then written under `gen/`.
