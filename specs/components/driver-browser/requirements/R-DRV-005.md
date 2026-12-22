# R-DRV-005

**R-DRV-005** — When a step of `provision` fails, its report MUST name
  the step and say why, as `specs/architecture/test-driver-browser.md`'s
  "Environment" states (`D448`): `ok` false, `versions` `{}`,
  `lockfile_sha256` null and `reason`
  `browser environment: <step> failed: <detail>`. A failed launch of an
  installed Chromium MUST NOT run `playwright install chromium`.
