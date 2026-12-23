# hotdocs-criterion: sha256:99773d03d10f6ba8867a01e4efdafec2d3cb597e6055ce6b8df6017f805acde9
import json
import shutil
from pathlib import Path

import pytest

import verifier_orchestrator


COMPONENT_MD = (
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
    "Doubles a number.\n"
)

PRODUCT_MD = (
    "---\n"
    "id: P-FOO\n"
    "title: Foo capability\n"
    "status: draft\n"
    "owners: [team]\n"
    "---\n"
    "\n"
    "# Foo capability\n"
    "\n"
    "Users can double numbers.\n"
)

REQUIREMENT_MD = (
    "# R-FOO-001\n"
    "\n"
    "**R-FOO-001** \u2014 `double(x)` MUST return a `Box` whose `value` is `x + x`.\n"
)

LIBRARY_MD = (
    "# Library\n"
    "\n"
    "```\n"
    "double(x: int) -> Box\n"
    "```\n"
)

MODULE_SOURCE = (
    "class Box:\n"
    "    def __init__(self, value):\n"
    "        self.value = value\n"
    "\n"
    "\n"
    "def double(x):\n"
    "    return Box(x + x)\n"
)

PROBE_SOURCE = (
    "class _Report:\n"
    "    def __init__(self):\n"
    "        self.ok = True\n"
    "        self.findings = []\n"
    "\n"
    "    def to_dict(self):\n"
    "        return dict(ok=self.ok, findings=list(self.findings))\n"
    "\n"
    "\n"
    "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
    "    return _Report()\n"
)

COMPILER_STANDIN = (
    "import re\n"
    "from dataclasses import dataclass, field\n"
    "from pathlib import Path\n"
    "\n"
    "GATE_VERSION = 'criterion-compiler@1.0.0'\n"
    "\n"
    "\n"
    "@dataclass\n"
    "class ParsedCriterion:\n"
    "    criterion_id: str = ''\n"
    "    covers: str = ''\n"
    "    kind: str = ''\n"
    "    gherkin: str = ''\n"
    "    file: str = ''\n"
    "\n"
    "\n"
    "@dataclass\n"
    "class InterfaceSurface:\n"
    "    functions: dict = field(default_factory=dict)\n"
    "    types: dict = field(default_factory=dict)\n"
    "    module_name: str = ''\n"
    "\n"
    "\n"
    "@dataclass\n"
    "class CompileReport:\n"
    "    outputs: list = field(default_factory=list)\n"
    "    gate_version: str = GATE_VERSION\n"
    "    summary: dict = field(default_factory=dict)\n"
    "\n"
    "\n"
    "def _source(gherkin):\n"
    "    m = re.search(r'equals (-?[0-9]+)', gherkin or '')\n"
    "    n = m.group(1) if m else '0'\n"
    "    return ('import foo\\n\\n\\ndef test_criterion():\\n'\n"
    "            '    result = foo.double(3)\\n'\n"
    "            '    assert result.value == ' + n + '\\n')\n"
    "\n"
    "\n"
    "def compile_criterion(criterion, surface=None):\n"
    "    g = criterion.get('gherkin') if isinstance(criterion, dict) else getattr(criterion, 'gherkin', '')\n"
    "    return {'status': 'compiled', 'source': _source(g)}\n"
    "\n"
    "\n"
    "def _gherkin(text):\n"
    "    lines = text.splitlines()\n"
    "    out = []\n"
    "    inside = False\n"
    "    for line in lines:\n"
    "        if not inside and line.strip().startswith('```gherkin'):\n"
    "            inside = True\n"
    "            continue\n"
    "        if inside and line.strip().startswith('```'):\n"
    "            break\n"
    "        if inside:\n"
    "            out.append(line)\n"
    "    return '\\n'.join(out)\n"
    "\n"
    "\n"
    "def compile(component_id, repo_root, target='pytest', out_dir=None):\n"
    "    repo_root = Path(repo_root)\n"
    "    slug = component_id[5:] if component_id.startswith('comp-') else component_id\n"
    "    out = Path(out_dir) if out_dir is not None else repo_root / 'verification' / slug / 'compiled'\n"
    "    if not out.is_absolute():\n"
    "        out = repo_root / out\n"
    "    out.mkdir(parents=True, exist_ok=True)\n"
    "    outputs = []\n"
    "    skipped = 0\n"
    "    acc = repo_root / 'specs' / 'components' / slug / 'acceptance'\n"
    "    for f in sorted(acc.glob('*.md')):\n"
    "        text = f.read_text(encoding='utf-8')\n"
    "        m = re.search(r'^Kind: (\\S+)', text, re.M)\n"
    "        if not m or m.group(1) != 'compiled':\n"
    "            skipped += 1\n"
    "            continue\n"
    "        cid = f.stem\n"
    "        cov = re.search(r'Covers: (\\S+)', text)\n"
    "        dest = out / ('test_' + cid.lower().replace('-', '_') + '.py')\n"
    "        dest.write_text(_source(_gherkin(text)), encoding='utf-8')\n"
    "        try:\n"
    "            rel = str(dest.relative_to(repo_root))\n"
    "        except ValueError:\n"
    "            rel = str(dest)\n"
    "        outputs.append({'criterion_id': cid, 'covers': cov.group(1) if cov else '',\n"
    "                        'status': 'compiled', 'file': rel})\n"
    "    return CompileReport(outputs=outputs, gate_version=GATE_VERSION,\n"
    "                         summary={'compiled': len(outputs), 'errors': 0,\n"
    "                                  'skipped_non_compiled_kind': skipped})\n"
)


def acceptance_md(expected):
    return (
        "# AC-FOO-001\n"
        "\n"
        "Covers: R-FOO-001\n"
        "Kind: compiled\n"
        "\n"
        "```gherkin\n"
        "Given a number is 3\n"
        "When double is invoked with [number]\n"
        "Then value equals " + str(int(expected)) + "\n"
        "```\n"
    )


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def find_live_compiler():
    here = Path(verifier_orchestrator.__file__).resolve()
    candidates = []
    try:
        live = (here.parents[1] / "spec-bundle-assembler").resolve().parents[1]
        candidates.append(live)
    except (IndexError, OSError):
        pass
    candidates.extend(here.parents)
    for base in candidates:
        src = base / "pipeline" / "criterion-compiler"
        if (src / "criterion_compiler.py").is_file() or (
            src / "criterion_compiler" / "__init__.py"
        ).is_file():
            return src
    return None


def install_compiler(root):
    dst = root / "pipeline" / "criterion-compiler"
    src = find_live_compiler()
    if src is not None:
        shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__"))
    else:
        write(dst / "criterion_compiler.py", COMPILER_STANDIN)


def build_fixture(root, expected):
    root.mkdir(parents=True, exist_ok=True)
    comp = root / "specs" / "components" / "foo"
    write(comp / "component.md", COMPONENT_MD)
    write(comp / "constraints.md", "None.\n")
    write(comp / "requirements" / "R-FOO-001.md", REQUIREMENT_MD)
    write(comp / "interface" / "library.md", LIBRARY_MD)
    write(comp / "acceptance" / "AC-FOO-001.md", acceptance_md(expected))
    write(root / "specs" / "product" / "foo.md", PRODUCT_MD)
    write(root / "specs" / "glossary.md", "# Glossary\n\n- **Box** \u2014 a value holder.\n")
    write(root / "gen" / "foo" / "foo.py", MODULE_SOURCE)
    write(root / "gen" / "test-probe" / "test_probe.py", PROBE_SOURCE)
    install_compiler(root)
    return root


@pytest.fixture(scope="module")
def passing_root(tmp_path_factory):
    return build_fixture(tmp_path_factory.mktemp("pass") / "repo", 6)


@pytest.fixture(scope="module")
def failing_root(tmp_path_factory):
    return build_fixture(tmp_path_factory.mktemp("fail") / "repo", 7)


def test_passing_json_and_text(passing_root, capsys):
    capsys.readouterr()
    code = verifier_orchestrator.main(
        ["comp-foo", "--repo-root=" + str(passing_root), "--format=json"]
    )
    out = capsys.readouterr().out
    assert code == 0
    report = json.loads(out)
    assert report["overall"] == "pass"

    code = verifier_orchestrator.main(
        ["comp-foo", "--repo-root", str(passing_root), "--format", "text"]
    )
    out = capsys.readouterr().out
    assert code == 0
    lines = [line for line in out.splitlines() if line.strip()]
    assert lines[0] == "comp-foo: pass"
    assert len(lines) >= 2
    criterion_lines = lines[1:]
    for line in criterion_lines:
        assert line[0] in (" ", "\t")
    stripped = [line.strip() for line in criterion_lines]
    assert "AC-FOO-001: pass" in stripped


def test_failing_returns_1(failing_root, capsys):
    capsys.readouterr()
    code = verifier_orchestrator.main(["comp-foo", "--repo-root=" + str(failing_root)])
    capsys.readouterr()
    assert code == 1


def usage_cases(root):
    r = str(root)
    return [
        [],
        ["comp-foo", "--repo-root=" + r, "--format=bogus"],
        ["comp-foo", "--repo-root=" + r, "--hotdocs-smoke-unknown"],
        ["comp-foo", "--repo-root"],
        ["comp-nope", "--repo-root=" + r],
    ]


def test_usage_errors_return_2(passing_root, capsys):
    for argv in usage_cases(passing_root):
        capsys.readouterr()
        code = verifier_orchestrator.main(list(argv))
        err = capsys.readouterr().err
        assert code == 2, argv
        assert "hotdocs verify-component" in err, argv
        assert "hotdocs verify" not in err.replace("hotdocs verify-component", ""), argv