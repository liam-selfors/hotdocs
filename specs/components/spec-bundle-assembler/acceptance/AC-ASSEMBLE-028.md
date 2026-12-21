# AC-ASSEMBLE-028

Covers: R-ASSEMBLE-013
Kind: generated-test

```gherkin
Given a component comp-foo depending on comp-bar, whose
  interface/library.md names a type "Zebra" on one line and a type
  "Apple" on a later line, owning neither, and a component comp-baz that
  owns interface/data/Zebra.md and interface/data/Apple.md
When assemble and assemble_criterion run for comp-foo
Then in each result dependency_interfaces["comp-bar"] holds comp-bar's
  own content first, then Apple's section, then Zebra's
```
