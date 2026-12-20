# R-KPY-004

**R-KPY-004** — `provision(repo_root)` MUST return a `ProvisionResult`
and never raise (`D345`). First, when
`<repo_root>/environments/python/python-version` is a file whose
stripped text `pin` is non-empty, `platform.python_version()` of the
running interpreter must equal `pin` or start with `pin + "."` (`3.1`
does not match `3.14.6`); else it returns, before anything is created,
`ok` false with `reason`
`python environment: needs Python <pin>, found <version>`.

When `<repo_root>/environments/python/requirements.lock` is not a file,
it writes nothing and its `interpreter` is `sys.executable`,
`lockfile_sha256` `None`; with a lock, `R-KPY-005` applies. Either way
`versions` is the JSON object printed by running
`[interpreter, "-I", "-c", <program>, str(repo_root / "gen"), <lock>, <upstreams>]`
(30-second timeout), `<lock>` being `str` of the lock's path when the
lock is a file and `""` otherwise, and `<upstreams>` the declared
upstream distributions (`D415`) joined by `,`: the `distribution` of
each table of the `upstream` list of `<repo_root>/hotdocs.toml`, read
with `tomllib`, that is a string, in file order, and `""` when the file
is missing, does not parse or has no such list. The program is exactly
these 26 lines (`D410`):

    import ast,json,pathlib,platform,re,sys
    from importlib.metadata import distributions,packages_distributions
    n=lambda s:re.sub(r'[-_.]+','-',s.lower())
    w=lambda l:n(re.split(r'[=<>!~\[;@ ]',l.strip(),maxsplit=1)[0])
    D={}
    for d in distributions():D.setdefault(n(str(d.metadata['Name'])),d)
    R={'pytest'}|{k for k,d in D.items() if any(e.group=='pytest11' for e in d.entry_points)}
    M=packages_distributions()
    g=pathlib.Path(sys.argv[1])
    for f in sorted(g.rglob('*.py')) if g.is_dir() else []:
     if '__pycache__' in f.parts:continue
     try:t=ast.parse(f.read_bytes())
     except (SyntaxError,ValueError):continue
     for x in ast.walk(t):
      ms=[a.name for a in x.names] if isinstance(x,ast.Import) else [x.module] if isinstance(x,ast.ImportFrom) and not x.level and x.module else []
      for m in ms:R|={n(k) for k in M.get(m.split('.')[0],[])}
    if sys.argv[2]:R|={w(l) for l in pathlib.Path(sys.argv[2]).read_text(encoding='utf-8').splitlines() if l.strip() and l.strip()[0] not in '#-'}
    if sys.argv[3:]:R|={n(x) for x in sys.argv[3].split(',') if x}
    S={};Q=sorted(R)
    while Q:
     k=Q.pop()
     if k in S or k not in D:continue
     S[k]=D[k].version
     for q in D[k].requires or []:
      if 'extra' not in q.partition(';')[2]:Q.append(n(re.match(r'[A-Za-z0-9._-]*',q.strip()).group()))
    print(json.dumps({'python':platform.python_version(),'packages':dict(sorted(S.items()))}))

So `packages` maps each normalized name to its version, sorted, for
the dependency closure of `pytest`, every distribution with a
`pytest11` entry point, every distribution providing a top-level module
that a Python file under `gen/` imports (an absolute import; a relative
one never counts), with a lock every name it lists, and every declared
upstream distribution. The closure
follows each `Requires-Dist` whose marker does not mention `extra`, and
skips names that are not installed. A missing `gen/` contributes
nothing. Then, when a pin was read, `versions["python"]` is replaced by
`pin`; without one it stays the full version.

When it exits non-zero, times out or prints no JSON object, the result
is `ok` false with `reason` `python environment: python version check failed`.
Every failure has `versions` `{}` and `interpreter` `None`;
`lockfile_sha256` is the lock's whenever the lock exists.
