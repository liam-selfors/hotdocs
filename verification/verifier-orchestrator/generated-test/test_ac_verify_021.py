# hotdocs-criterion: sha256:18f9c81b5603b666af282403ef27f401c64553e6d018f3800ab2323ccf234e14
import json
import re
import shutil
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


ASSEMBLER_SOURCE = (
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'criterion_id': criterion_id,\n"
    "        'covers': 'R-FOO-001',\n"
    "        'criterion_text': 'criterion text',\n"
    "        'requirement_text': 'requirement text',\n"
    "        'interface': 'make_box(value)',\n"
    "        'glossary': '',\n"
    "        'dependency_interfaces': {},\n"
    "        'testing': '',\n"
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
    "\n"
    "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
    "    return _Report()\n"
)


def live_root():
    return (
        Path(verifier_orchestrator.__file__).resolve().parents[1]
        / "spec-bundle-assembler"
    ).resolve().parents[1]


def build_fixture(root, passing):
    comp = root / "specs" / "components" / "foo"
    write(
        comp / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [team]\n"
        "depends_on: []\n"
        "realizes: [P-FOO]\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Foo puts a value in a box.\n",
    )
    write(
        root / "specs" / "product" / "foo.md",
        "---\n"
        "id: P-FOO\n"
        "title: Foo capability\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "\n"
        "# Foo capability\n"
        "\n"
        "Boxes values.\n",
    )
    write(root / "specs" / "glossary.md", "# Glossary\n\n- **Box** - a holder of one value.\n")
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(
        comp / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n"
        "\n"
        "**R-FOO-001** - `make_box(value)` MUST return an object whose\n"
        "`value` attribute is `value`.\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n"
        "\n"
        "```\n"
        "make_box(value: int) -> Box\n"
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
        "Given a n is 5\n"
        "When make_box is invoked with [n]\n"
        "Then value equals 5\n"
        "```\n",
    )
    body = "value" if passing else "value + 1"
    write(
        root / "gen" / "foo" / "foo.py",
        "class Box:\n"
        "    def __init__(self, value):\n"
        "        self.value = value\n"
        "\n"
        "\n"
        "def make_box(value):\n"
        "    return Box(" + body + ")\n",
    )
    write(root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py", ASSEMBLER_SOURCE)
    write(root / "gen" / "test-probe" / "test_probe.py", PROBE_SOURCE)
    src = live_root() / "pipeline" / "criterion-compiler"
    dst = root / "pipeline" / "criterion-compiler"
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__"))
    return root


def test_passing_json_and_text(tmp_path, capfd):
    root = build_fixture(tmp_path / "repo", True)

    capfd.readouterr()
    code = verifier_orchestrator.main(["comp-foo", "--repo-root=" + str(root), "--format=json"])
    out, err = capfd.readouterr()
    assert code == 0, (out, err)
    report = json.loads(out)
    assert report["overall"] == "pass"

    code = verifier_orchestrator.main(["comp-foo", "--repo-root", str(root), "--format", "text"])
    out, err = capfd.readouterr()
    assert code == 0, (out, err)
    lines = [line for line in out.splitlines() if line.strip()]
    assert lines[0] == "comp-foo: pass"
    assert len(lines) >= 2
    crit = lines[1]
    assert crit[:1] in (" ", "\t")
    assert crit.strip() == "AC-FOO-001: pass"


def test_failing_returns_1(tmp_path, capfd):
    root = build_fixture(tmp_path / "repo", False)
    capfd.readouterr()
    code = verifier_orchestrator.main(["comp-foo", "--repo-root=" + str(root)])
    out, err = capfd.readouterr()
    assert code == 1, (out, err)


def check_usage(argv, capfd):
    capfd.readouterr()
    code = verifier_orchestrator.main(argv)
    out, err = capfd.readouterr()
    assert code == 2, (argv, out, err)
    assert "hotdocs verify-component" in err, (argv, err)
    assert re.search(r"hotdocs verify(?!-component)", err) is None, (argv, err)


def test_usage_errors(tmp_path, capfd):
    root = build_fixture(tmp_path / "repo", True)
    r = str(root)
    check_usage([], capfd)
    check_usage(["comp-foo", "--repo-root=" + r, "--format=bogus"], capfd)
    check_usage(["comp-foo", "--repo-root=" + r, "--hotdocs-smoke-unknown"], capfd)
    check_usage(["comp-foo", "--repo-root"], capfd)
    check_usage(["comp-nope", "--repo-root=" + r], capfd)