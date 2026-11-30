# AC-LOOP-010

Covers: R-LOOP-006
Kind: generated-test

```gherkin
Given a repo_root with gen/widget/widget.py, the PNG files
  .hotdocs/screenshots/widget/test_ac_widget_002/final-2.png and
  .../test_ac_widget_002/final-1.png (any bytes), an llm-endpoint
  stand-in recording each prompt, and an llm-vision stand-in whose
  complete_with_images records its arguments and returns {"text":
  "{\"result\": \"pass\", \"rationale\": \"fine\"}", "model": "m",
  "backend": "injected", "model_call_error": None}
When test_author, judge = make_closures("m", 0, repo_root) and judge is
  called with {"component_id": "comp-widget", "criterion_text":
  "Covers: R-WIDGET-001\nScreenshots: AC-WIDGET-002\nThe page looks right",
  "requirement_text": "REQ", "interface": "IFACE"}
Then judge returned {"result": "pass", "rationale": "fine"};
  complete_with_images was called once, its images exactly the paths
  of final-1.png then final-2.png, its model "m" and repo_root that
  repo_root, its prompt containing "The page looks right", "REQ" and
  "Judge only what these screenshots show; they are the pages the named criteria left open."
  and the llm-endpoint stand-in's complete was never called

Given the same, with no .hotdocs/screenshots/ directory
When judge is called with that bundle
Then it returns {"result": "fail", "rationale": "judge unavailable: no screenshots for AC-WIDGET-002"}
  and neither stand-in was called
```
