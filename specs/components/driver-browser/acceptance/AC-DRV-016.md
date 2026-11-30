# AC-DRV-016

Covers: R-DRV-002
Kind: generated-test

```gherkin
Given a page d.html written under tmp_path whose body holds exactly
  <p id="x">x</p>, opened with the session's open
When page.find(css="#x").drag is read, then page.goto, then the
  session's launch
Then each read raises an exception that is an instance of
  AttributeError and whose type is named DriverMisuse, with the
  messages, in order,
  "browser driver: Element has no drag; see specs/architecture/test-driver-browser.md",
  "browser driver: Page has no goto; see specs/architecture/test-driver-browser.md"
  and
  "browser driver: Session has no launch; see specs/architecture/test-driver-browser.md",
  and page.find(css="#x").drag_by and page.url are read without raising
```
