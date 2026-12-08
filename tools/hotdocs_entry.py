#!/usr/bin/env python3
"""hotdocs_entry.py — the console entry point behind the `hotdocs` command.

HAND-AUTHORED REPO TOOL, not a spec-driven component (SPEC_GUIDELINES.md
§1's `tools/` entry). It does one thing: load the `hotdocs-cli`
component's module by path from the tool root's `gen/hotdocs-cli/` and
hand `argv` to its `run`, passing the tool root every project's
components fall back to (D199). The tool root is the `_tool/` directory
beside this file in an installed package (`tools/build_dist.py`, D358),
else this repository, for an editable install (`pip install -e <repo>`).
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

_PACKAGED = Path(__file__).resolve().parent / "_tool"
TOOL_ROOT = _PACKAGED if _PACKAGED.is_dir() else Path(__file__).resolve().parents[1]
_MODULE_PATH = TOOL_ROOT / "gen" / "hotdocs-cli" / "hotdocs_cli.py"


def main(argv: list[str] | None = None) -> int:
    if not _MODULE_PATH.is_file():
        # D404: name what was found and the install modes that work, not a
        # path derived from wherever this file happens to sit.
        where = ("the installed package's tool root" if _PACKAGED.is_dir()
                 else f"no tool root: {Path(__file__).resolve().parent} has no `_tool/` "
                      f"and is not inside a hotdocs checkout")
        print(
            f"hotdocs: cannot find the hotdocs-cli component ({where}; looked for "
            f"{_MODULE_PATH}). This install is incomplete. Supported installs: "
            f"`pip install hotdocs` (or pipx/uv), `pip install <checkout or git URL>`, "
            f"`brew install liam-selfors/hotdocs/hotdocs`, "
            f"or `pip install -e <checkout>`. Uninstall hotdocs, then install it one "
            f"of those ways.",
            file=sys.stderr,
        )
        return 2
    spec = importlib.util.spec_from_file_location("hotdocs_cli", _MODULE_PATH)
    module = importlib.util.module_from_spec(spec)
    sys.modules["hotdocs_cli"] = module
    spec.loader.exec_module(module)
    args = sys.argv[1:] if argv is None else argv
    # `run` is the injectable form; a hotdocs-cli generated before it
    # existed takes the same keywords on `main`.
    entry = getattr(module, "run", None) or module.main
    return int(entry(args, tool_root=TOOL_ROOT) or 0)


if __name__ == "__main__":
    sys.exit(main())
