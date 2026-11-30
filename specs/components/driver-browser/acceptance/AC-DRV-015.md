# AC-DRV-015

Covers: R-DRV-002
Kind: generated-test

```gherkin
Given a page t.html written under tmp_path whose body holds exactly
  <pre id="log">{"id":"a"}\n{"id":"b"}\n</pre>, then
  <table><tr id="row"><td>customers</td><td>email</td><td>string</td></tr></table>,
  then <p class="p">  one   two  </p><p class="p">three</p>
When it is opened and read
Then find(css="#log").text() is "{\"id\":\"a\"}\n{\"id\":\"b\"}",
  find(css="#row").text() is "customers email string", and
  find(css="p.p").texts() is ["one two", "three"]
```
