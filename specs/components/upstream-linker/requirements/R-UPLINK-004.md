# R-UPLINK-004

**R-UPLINK-004** — `resolve(repo_root)` MUST return `{}`, starting no
  process, when `load_upstreams` returns `[]`. Otherwise it runs
  `[environment_python(repo_root), "-I", "-c", <program>, <arg>]`,
  `<arg>` being `json.dumps` of the list of `[name, distribution]`
  pairs in declaration order, capturing stdout and stderr as text, with
  a 60-second timeout. `hotdocs` never imports an upstream itself. The
  program is exactly these 12 lines:

      import json,sys
      import importlib.metadata as m
      from pathlib import Path
      o=[]
      for name,dist in json.loads(sys.argv[1]):
       try:d=m.distribution(dist)
       except m.PackageNotFoundError:o.append({'name':name,'error':'missing'});continue
       e=[x for x in d.entry_points if x.group=='hotdocs.projects']
       if len(e)!=1:o.append({'name':name,'error':'entry_points','count':len(e)});continue
       try:o.append({'name':name,'version':d.version,'root':str(Path(e[0].load()()).resolve())})
       except Exception as x:o.append({'name':name,'error':'load','detail':type(x).__name__+': '+str(x)})
      print(json.dumps(o))

  Its result is the last non-empty stdout line, decoded as JSON. When
  the process cannot be started, exits non-zero, times out or prints no
  such JSON list, it raises
  `UpstreamError("upstream lookup failed: <detail>")`, `<detail>` the
  last non-empty stderr line, stripped, or `no output` when there is
  none.

  Then, for each upstream in declaration order, it raises
  `UpstreamError` with the first message that applies:

  - `error` `missing`:
    `upstream <name>: <distribution> is not installed in the python environment`;
  - `error` `entry_points`:
    `upstream <name>: <distribution> declares no hotdocs.projects entry point`
    when `count` is `0`, else
    `upstream <name>: <distribution> declares <count> hotdocs.projects entry points`;
  - `error` `load`:
    `upstream <name>: <distribution>'s hotdocs.projects entry point failed: <detail>`;
  - `<root>/gen` is not a directory:
    `upstream <name>: tool root <root> has no gen/`;
  - `<root>/specs` is not a directory:
    `upstream <name>: tool root <root> has no specs/`.

  With no error it returns, in declaration order, each `name` mapped to
  `{"distribution": <distribution>, "version": <version>, "root":
  Path(<root>)}`. An `UpstreamError` from `load_upstreams` or
  `environment_python` propagates.
