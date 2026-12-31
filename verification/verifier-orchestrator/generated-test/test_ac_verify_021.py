# hotdocs-criterion: sha256:6aa3a0d47c32b7616bf61285dadb0a08ccb6c87ded653479a5be1358f107af43
import json
import re
import shutil
from pathlib import Path

import verifier_orchestrator


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def live_root():
    return (
        Path(verifier_orchestrator.__file__).resolve().parents[1]
        / "spec-bundle-assembler"
    ).resolve().parents[1]


ASSEMBLER_SOURCE = (
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'criterion_id': criterion_id,\n"
    "        'covers': 'R-FOO-001',\n"
    "        'criterion_text': 'criterion text',\n"
    "        'requirement_text': 'requirement text',\n"
    "        'interface': 'interface text',\n"
    "        'glossary': 'glossary text',\n"
    "        'dependency_interfaces': {},\n"
    "        'testing': '',\n"
    "        'fixtures': {},\n"
    "    }\n"
)

PROBE_SOURCE = (
    "class _Report:\n"
    "    def __init__(self):\n"
    "        self.ok = True\n"
    "        self.findings = []\n"
    "    def to_dict(self):\n"
    "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
    "\n"
    "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
    "    return _Report()\n"
)


def build_fixture(root, expected):
    root.mkdir(parents=True, exist_ok=True)
    comp = root / "specs" / "components" / "foo"
    write(
        comp / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [a]\n"
        "depends_on: []\n"
        "realizes: [P-FOO]\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Boxes a value.\n",
    )
    write(
        root / "specs" / "product" / "P-FOO.md",
        "---\n"
        "id: P-FOO\n"
        "title: Foo capability\n"
        "status: draft\n"
        "owners: [a]\n"
        "---\n"
        "\n"
        "# Foo capability\n"
        "\n"
        "Boxing values.\n",
    )
    write(root / "specs" / "glossary.md", "# Glossary\n\n- **Box** - a value holder.\n")
    write(
        comp / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n"
        "\n"
        "**R-FOO-001** - `make_box(x)` MUST return an object whose `value` is `x`.\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n"
        "\n"
        "```\n"
        "make_box(x) -> Box\n"
        "```\n",
    )
    write(
        comp / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n"
        "\n"
        "Covers: R-FOO-001\n"
        "Kind: compiled\n"
        "\n"
        "```gherkin\n"
        "Given a n is 2\n"
        "When make_box is invoked with [n]\n"
        "Then value equals " + json.dumps(expected) + "\n"
        "```\n",
    )
    write(
        root / "gen" / "foo" / "foo.py",
        "import types\n"
        "\n"
        "\n"
        "def make_box(x):\n"
        "    return types.SimpleNamespace(value=x)\n",
    )
    write(
        root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        ASSEMBLER_SOURCE,
    )
    write(root / "gen" / "test-probe" / "test_probe.py", PROBE_SOURCE)
    src = live_root() / "pipeline" / "criterion-compiler"
    shutil.copytree(
        src,
        root / "pipeline" / "criterion-compiler",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    return root


def assert_usage(err):
    assert "hotdocs verify-component" in err
    assert re.search(r"hotdocs verify(?!-component)", err) is None


def test_passing_json_and_text(tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    root = build_fixture(tmp_path / "repo", 2)

    code = verifier_orchestrator.main(
        ["comp-foo", "--repo-root=" + str(root), "--format=json"]
    )
    out = capsys.readouterr().out
    assert code == 0, out
    report = json.loads(out)
    assert report["overall"] == "pass"
    assert report["component_id"] == "comp-foo"

    code = verifier_orchestrator.main(
        ["comp-foo", "--repo-root", str(root), "--format", "text"]
    )
    out = capsys.readouterr().out
    assert code == 0, out
    lines = [line for line in out.splitlines() if line.strip()]
    assert lines[0] == "comp-foo: pass"
    assert len(lines) >= 2
    criterion_lines = [l for l in lines[1:] if l.strip().startswith("AC-FOO-001:")]
    assert criterion_lines, out
    for line in lines[1:]:
        assert line[:1].isspace(), line
    assert criterion_lines[0].strip() == "AC-FOO-001: pass"


def test_failing_returns_1(tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    root = build_fixture(tmp_path / "repo", 3)
    code = verifier_orchestrator.main(["comp-foo", "--repo-root=" + str(root)])
    capsys.readouterr()
    assert code == 1


def test_usage_errors(tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    root = build_fixture(tmp_path / "repo", 2)
    cases = [
        [],
        ["comp-foo", "--repo-root=" + str(root), "--format=bogus"],
        ["comp-foo", "--repo-root=" + str(root), "--hotdocs-smoke-unknown"],
        ["comp-foo", "--repo-root"],
        ["comp-nope", "--repo-root=" + str(root)],
    ]
    for argv in cases:
        code = verifier_orchestrator.main(argv)
        captured = capsys.readouterr()
        assert code == 2, (argv, captured.out, captured.err)
        assert_usage(captured.err)