# hotdocs-criterion: sha256:436b6805d18a09c1d0b2376d48d3438568ccf0721c15d8d683b6aaa0ab427dea
import os
import subprocess
import sys
import shutil
from pathlib import Path

import criterion_compiler


COMPONENT_SLUG = "widget"
COMPONENT_ID = "comp-widget"


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _build_fixture(repo_root):
    comp = repo_root / "specs" / "components" / COMPONENT_SLUG
    _write(
        comp / "component.md",
        "---\n"
        "id: comp-widget\n"
        "title: Widget\n"
        "status: draft\n"
        "owners: [widget-team]\n"
        "depends_on: []\n"
        "sealed: true\n"
        "source_path: legacy/widget/\n"
        "---\n"
        "\n"
        "# Widget\n"
        "\n"
        "A small fixture component.\n",
    )
    _write(comp / "constraints.md", "# Constraints\n\nNone.\n")

    _write(
        comp / "interface" / "library.md",
        "# Library\n"
        "\n"
        "```\n"
        "add(a: int, b: int) -> int\n"
        "make_thing(name: str, size: int = 1) -> Thing\n"
        "```\n",
    )
    _write(
        comp / "interface" / "data" / "Thing.md",
        "# `Thing`\n"
        "\n"
        "A thing.\n"
        "\n"
        "```json\n"
        "{\"name\": \"x\", \"size\": 1}\n"
        "```\n",
    )

    criteria = {
        "001": (
            "Given a left is 1\n"
            "When add is invoked with {\"a\": left, \"b\": 2}\n"
            "Then value equals 3\n"
        ),
        "002": (
            "Given a Thing with name: \"box\", size: 4\n"
            "When make_thing is invoked with {\"name\": \"box\", \"size\": 4}\n"
            "Then size equals 4\n"
        ),
        "003": (
            "Given a payload is {\"k\": [1, 2.5, true, null], \"s\": \"a\"}\n"
            "When add is invoked with [1, 2]\n"
            "Then total equals {\"k\": [1, true, null], \"s\": \"zz\"}\n"
        ),
        "004": (
            "Given a name is \"hello\"\n"
            "Then items[0].label equals \"hello\"\n"
        ),
    }
    for num, steps in criteria.items():
        rid = "R-WIDGET-" + num
        aid = "AC-WIDGET-" + num
        _write(
            comp / "requirements" / (rid + ".md"),
            "# " + rid + "\n"
            "\n"
            "**" + rid + "** — The widget MUST behave as criterion " + aid + " states.\n",
        )
        _write(
            comp / "acceptance" / (aid + ".md"),
            "# " + aid + "\n"
            "\n"
            "Covers: " + rid + "\n"
            "Kind: compiled\n"
            "\n"
            "```gherkin\n"
            + steps
            + "```\n",
        )


def _import_root():
    mod_file = Path(criterion_compiler.__file__).resolve()
    if mod_file.name == "__init__.py":
        return mod_file.parent.parent
    return mod_file.parent


def _run_cli(component_arg, repo_root, out_dir, hash_seed):
    script = (
        "import sys\n"
        "sys.path.insert(0, " + repr(str(_import_root())) + ")\n"
        "import criterion_compiler\n"
        "sys.exit(criterion_compiler.main(["
        + repr(component_arg) + ", "
        + repr("--target=pytest") + ", "
        + repr("--out=" + str(out_dir)) + ", "
        + repr("--repo-root=" + str(repo_root))
        + "]))\n"
    )
    env = dict(os.environ)
    env["PYTHONHASHSEED"] = str(hash_seed)
    existing = env.get("PYTHONPATH", "")
    paths = [str(_import_root())] + [p for p in sys.path if p]
    if existing:
        paths.append(existing)
    env["PYTHONPATH"] = os.pathsep.join(paths)
    proc = subprocess.run(
        [sys.executable, "-c", script],
        cwd=str(repo_root),
        env=env,
        capture_output=True,
        timeout=300,
    )
    return proc


def _snapshot(out_dir):
    files = {}
    if not out_dir.is_dir():
        return files
    for p in sorted(out_dir.rglob("*")):
        if p.is_file():
            files[p.relative_to(out_dir).as_posix()] = p.read_bytes()
    return files


def test_ac_compile_003_two_processes_produce_byte_identical_output(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build_fixture(repo_root)
    out_dir = tmp_path / "out"

    # Pick the component-id form the CLI accepts (full id first, bare slug as fallback).
    chosen = None
    first = None
    for candidate in (COMPONENT_ID, COMPONENT_SLUG):
        if out_dir.exists():
            shutil.rmtree(out_dir)
        proc = _run_cli(candidate, repo_root, out_dir, hash_seed=1)
        if proc.returncode != 2:
            chosen = candidate
            first = proc
            break
    assert chosen is not None, (
        "compile-criteria rejected both component id forms: "
        + repr(proc.stdout) + " " + repr(proc.stderr)
    )
    assert first.returncode in (0, 1), repr(first.stderr)
    snap1 = _snapshot(out_dir)
    assert snap1, "first run wrote no output files; stderr=" + repr(first.stderr)
    assert any(name.endswith(".py") for name in snap1), sorted(snap1)

    # Second run, in a separate process, against identical input content.
    shutil.rmtree(out_dir)
    second = _run_cli(chosen, repo_root, out_dir, hash_seed=12345)
    assert second.returncode == first.returncode, repr(second.stderr)
    snap2 = _snapshot(out_dir)

    assert sorted(snap1) == sorted(snap2)
    for name in snap1:
        assert snap1[name] == snap2[name], "output differs between runs: " + name