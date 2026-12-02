# Testing kind-sql

Tests import the module as `import kind_sql` and call its functions
directly; this component's own tests never use an `asset_runner`
fixture. The DuckDB command-line program, version 2.0.0 or later, is on
`PATH` where tests run; a test that needs it and does not find it
fails, never `pytest.skip`, `pytest.mark.skipif` or `importorskip`.

Fixtures: write each `.sql` file with `path.write_text(text,
encoding="utf-8", newline="")` (or `write_bytes` where a criterion gives
bytes) under pytest's `tmp_path`, exactly as shown, every line ending
in `\n`, and pass the `Path`.

No duckdb: make an empty directory and point `PATH` at it with
`monkeypatch.setenv("PATH", str(empty_dir))`. The module looks `duckdb`
up at call time, so the change takes effect at once.

A **fake duckdb**: in its own directory `<bin>` write a file named
`duckdb`, `chmod` it to `0o755`, and set `PATH` to `<bin>` alone with
`monkeypatch.setenv`. The logging fake holds exactly these lines, with
`<log>` the absolute path `<bin>/log.txt` and `<version line>`
`v2.0.1 (Cyanoptera) 8d78114e90` unless a criterion gives another; it
uses shell built-ins only, since nothing else is on `PATH`:

```
#!/bin/sh
if [ "$1" = "--version" ]; then echo "<version line>"; exit 0; fi
printf '%s\n' "ARGS $*" >> "<log>"
while IFS= read -r l; do printf '%s\n' "$l" >> "<log>"; case "$l" in *nosuch*) bad=1;; esac; done
if [ -n "$bad" ]; then echo "IO Error: Failed to download extension nosuch" >&2; exit 1; fi
echo '[{"a": 1}]'
```

So `log.txt` holds, per call other than `--version`, `ARGS ` and the
arguments, then each line of standard input. The failing fake holds
`#!/bin/sh\nexit 3\n`; the hanging fake `#!/bin/sh\nwhile :; do :; done\n`.

Named fixtures, each written exactly as shown, every line ending in
`\n`:

- `r.sql`:

  ```
  CREATE OR REPLACE VIEW active AS
  SELECT id, size FROM items WHERE state = '{state}';
  CREATE OR REPLACE VIEW totals AS
  SELECT count(*) AS n, sum(size) AS total FROM active;
  -- name: by_size
  SELECT id FROM active ORDER BY size;
  ```

- `ITEMS`, the tables value used with `r.sql`:
  `{"items": [{"id": "b", "size": 2, "state": "on"}, {"id": "a", "size": 5, "state": "on"}, {"id": "c", "size": 1, "state": "off"}]}`.

- `t.sql`:

  ```
  -- name: kinds
  SELECT typeof(s) AS s, typeof(b) AS b, typeof(i) AS i, typeof(f) AS f,
    typeof(j) AS j, typeof(n) AS n FROM t;
  -- name: typed
  SELECT d + 1 AS next_day, price * 2 AS twice, tags, meta, flag FROM things;
  -- name: none
  SELECT count(*) AS n FROM empty;
  ```

- `b.sql`:

  ```
  CREATE OR REPLACE VIEW good AS SELECT 1 AS x;
  CREATE OR REPLACE VIEW later AS SELECT * FROM nope;
  -- name: q
  SELECT x FROM good;
  ```

- `m.sql`:

  ```
  CREATE OR REPLACE VIEW v AS
  SELECT DISTINCT a.k - 2 AS d, -a.z AS nz, 'a<>b' AS s, "x=y" + 1 AS q,
    a.j->>'k' AS jk, struct_pack(k := 1.5) AS p, a.y::INT AS i,
    min(a.y) AS lo, MAX (a.y) AS hi, t1.c1 AS c1 -- 8 > 9
  FROM a JOIN b ON a.x != b.x LEFT JOIN c ON c.k IS NULL inner join d USING (k)
  WHERE NOT a.n <= 3 /* x >= 1 */ OR a.g = true AND -a.h < 0 AND a.f is not null;
  ```

- `c.sql`, the calibration file (the blank lines are empty):

  ```
  CREATE OR REPLACE VIEW open_tasks AS
  SELECT id, owner FROM tasks
  WHERE status <> 'done' AND priority >= 2;

  CREATE OR REPLACE VIEW owner_load AS
  SELECT o.name, count(t.id) AS n
  FROM owners o LEFT JOIN open_tasks t ON t.owner = o.name
  GROUP BY o.name;

  -- name: busy
  SELECT name FROM owner_load WHERE n > 1 ORDER BY name;
  ```

Catch failures with `pytest.raises(kind_sql.AssetError)` and compare
`str(excinfo.value)` exactly where a criterion gives the message.
Compare results with `==` against the exact values given. Never start
`duckdb` yourself.

All are `kind: generated-test`, calling the module's functions on SQL
files a test writes under `tmp_path`.
