# hotdocs-criterion: sha256:1bd0f0911ee81d0f6f3e3d497b7e95801f6a2768f7d3c77b50f2490631e4092b
"""AC-COMPILE-009: recompiling unchanged acceptance/ + interface/ content
against the same --out directory changes no output file's mtime or content.
"""

import os
from pathlib import Path

import criterion_compiler


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


SLUG = "widget"
COMPONENT_ID = "comp-" + SLUG


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _build_corpus(repo_root):
    comp = repo_root / "specs" / "components" / SLUG

    _write(
        comp / "component.md",
        "---\n"
        "id: " + COMPONENT_ID + "\n"
        "title: Widget\n"
        "status: draft\n"
        "owners: [test-team]\n"
        "depends_on: []\n"
        "sealed: true\n"
        "source_path: legacy/widget/\n"
        "---\n"
        "\n"
        "# Widget\n"
        "\n"
        "A fixture component that echoes text.\n",
    )

    _write(
        comp / "constraints.md",
        "# Constraints\n\nNone.\n",
    )

    _write(
        comp / "requirements" / "R-WIDGET-001.md",
        "# R-WIDGET-001\n"
        "\n"
        "**R-WIDGET-001** \u2014 `widget_echo` MUST return the text it is given.\n",
    )
    _write(
        comp / "requirements" / "R-WIDGET-002.md",
        "# R-WIDGET-002\n"
        "\n"
        "**R-WIDGET-002** \u2014 `widget_count` MUST return the number of items given.\n",
    )

    _write(
        comp / "interface" / "library.md",
        "# Library\n"
        "\n"
        "```\n"
        "widget_echo(text: str) -> Echo\n"
        "widget_count(items: list) -> Echo\n"
        "```\n",
    )
    _write(
        comp / "interface" / "data" / "Echo.md",
        "# `Echo`\n"
        "\n"
        "```json\n"
        '{"value": "hello", "count": 1}\n'
        "```\n",
    )

    _write(
        comp / "acceptance" / "AC-WIDGET-001.md",
        "# AC-WIDGET-001\n"
        "\n"
        "Covers: R-WIDGET-001\n"
        "Kind: compiled\n"
        "\n"
        "```gherkin\n"
        'Given a payload is "hello"\n'
        'When widget_echo is invoked with {"text": payload}\n'
        'Then value equals "hello"\n'
        "```\n",
    )
    _write(
        comp / "acceptance" / "AC-WIDGET-002.md",
        "# AC-WIDGET-002\n"
        "\n"
        "Covers: R-WIDGET-002\n"
        "Kind: compiled\n"
        "\n"
        "```gherkin\n"
        "Given a first is 1\n"
        'When widget_count is invoked with {"items": [first, 2, 3]}\n'
        "Then count equals 3\n"
        "```\n",
    )


def _snapshot(out_dir):
    snap = {}
    for p in sorted(out_dir.rglob("*")):
        if p.is_file():
            st = p.stat()
            snap[str(p.relative_to(out_dir))] = (st.st_mtime_ns, p.read_bytes())
    return snap


def test_ac_compile_009_recompile_unchanged_content_changes_no_output(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build_corpus(repo_root)
    out_dir = tmp_path / "out"

    first = criterion_compiler.compile(COMPONENT_ID, repo_root, target="pytest", out_dir=out_dir)
    outputs = field(first, "outputs")
    compiled = [o for o in outputs if field(o, "status") == "compiled"]
    assert compiled, "fixture must compile at least one criterion; got " + repr(outputs)

    files = [p for p in out_dir.rglob("*") if p.is_file()]
    assert files, "first compile wrote no output files"

    # Push every output file's mtime well into the past, so any rewrite by the
    # second run is detectable regardless of filesystem timestamp granularity.
    old_ns = 1_000_000_000 * 1_000_000_000
    for p in files:
        os.utime(p, ns=(old_ns, old_ns))

    before = _snapshot(out_dir)
    assert before

    criterion_compiler.compile(COMPONENT_ID, repo_root, target="pytest", out_dir=out_dir)

    after = _snapshot(out_dir)

    for rel, (mtime_ns, content) in before.items():
        assert rel in after, "output file " + repr(rel) + " disappeared on recompile"
        new_mtime_ns, new_content = after[rel]
        assert new_content == content, "content of " + repr(rel) + " changed on recompile"
        assert new_mtime_ns == mtime_ns, "mtime of " + repr(rel) + " changed on recompile"

    assert set(after) == set(before), (
        "recompile changed the set of output files: "
        + repr(sorted(set(after) ^ set(before)))
    )