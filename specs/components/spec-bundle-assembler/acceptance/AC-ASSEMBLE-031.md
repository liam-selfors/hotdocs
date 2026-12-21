# AC-ASSEMBLE-031

Covers: R-ASSEMBLE-019
Kind: generated-test

```gherkin
Given the library's upstream fixture (`testing.md`)
When b = assemble("comp-app", repo_root) is called
Then list(b.dependency_interfaces) == ["up:comp-foo"] and that text
  contains "foo(x: int) -> int"
And b.dependency_context == {"up:comp-foo": "Foo doubles a number."}
And b.dependency_usage["up:comp-foo"] contains "up__foo",
  "gen/up--foo/", "foo(x)" and "Double x."

When assemble_criterion("comp-app", "AC-APP-001", repo_root) is called
Then its dependency_interfaces["up:comp-foo"] contains "foo(x: int) -> int"

Given up / "gen" / "foo" / "foo.py" rewritten as "import nope_not_a_module\n"
When assemble("comp-app", repo_root) is called
Then it does not raise, and dependency_usage["up:comp-foo"] contains
  "up__foo" and "gen/up--foo/" and does not contain "foo(x)"
```
