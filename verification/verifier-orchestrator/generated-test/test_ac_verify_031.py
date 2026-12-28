# hotdocs-criterion: sha256:0f88788e5795a5a2ea9ce82e72a2d814ab8ad1acb3fb4e13e0769cf77bb81659
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def load_module(path, module_name):
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def sha_of(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


BUNDLE = {
    "component_id": "comp-qux",
    "criterion_id": "AC-QUX-001",
    "covers": "R-QUX-001",
    "criterion_text": "Given the table\nWhen it is read\nThen a is 1",
    "requirement_text": "R-QUX-001: qux reads its table.",
    "interface": "# Library\n\nNothing callable.",
    "glossary": "# Glossary",
    "dependency_interfaces": {},
    "testing": "",
    "fixtures": {},
}


def header_line():
    payload = json.dumps(
        {k: BUNDLE[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


FAKE_ADAPTER = (
    "from pathlib import Path\n"
    "\n"
    "KIND = 'fake'\n"
    "\n"
    "def layout_errors(*args, **kwargs):\n"
    "    return []\n"
    "\n"
    "def surface(*args, **kwargs):\n"
    "    return {'names': []}\n"
    "\n"
    "def guidance():\n"
    "    return {'generator': 'Fake generator text.', 'test_author': 'Fake test text.'}\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {'ok': True, 'reason': '', 'versions': {'fake': '1.0'}, 'lockfile_sha256': None}\n"
    "\n"
    "def asset_runner(asset_file):\n"
    "    def run(entry, args):\n"
    "        for line in Path(asset_file).read_text().splitlines():\n"
    "            key, _, value = line.partition('=')\n"
    "            if key == entry:\n"
    "                return int(value)\n"
    "        raise KeyError(entry)\n"
    "    return run\n"
    "\n"
    "def strength_sites(asset_file):\n"
    "    return [{'description': '1: a'}, {'description': '2: b'}]\n"
    "\n"
    "def apply_site(asset_file, site):\n"
    "    path = Path(asset_file)\n"
    "    number = int(site['description'].split(':')[0])\n"
    "    lines = path.read_text().splitlines()\n"
    "    key, _, value = lines[number - 1].partition('=')\n"
    "    lines[number - 1] = key + '=' + str(int(value) + 1)\n"
    "    path.write_text('\\n'.join(lines) + '\\n')\n"
)


FAKE_PROBE = (
    "class ProbeReport:\n"
    "    def __init__(self):\n"
    "        self.ok = True\n"
    "        self.findings = []\n"
    "\n"
    "    def to_dict(self):\n"
    "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
    "\n"
    "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
    "    return ProbeReport()\n"
)


def fake_assembler_source():
    return (
        "BUNDLE = " + repr(BUNDLE) + "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return dict(BUNDLE)\n"
    )


def build_fixture(repo_root, with_assets):
    repo_root = Path(repo_root)
    frontmatter = (
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [qux-team]\n"
        "realizes: [P-QUX]\n"
    )
    if with_assets:
        frontmatter += "assets: [fake:data/table.txt]\n"
    frontmatter += "---\n\n# Qux\n\nQux reads a table.\n"
    write(repo_root / "specs" / "components" / "qux" / "component.md", frontmatter)
    write(
        repo_root / "specs" / "product" / "qux.md",
        "---\nid: P-QUX\ntitle: Qux capability\nstatus: draft\nowners: [qux-team]\n---\n\n# P-QUX\n\nQux.\n",
    )
    write(
        repo_root / "specs" / "components" / "qux" / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n\n**R-QUX-001** — qux reads its table.\n",
    )
    write(
        repo_root / "specs" / "components" / "qux" / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n\nCovers: R-QUX-001\nKind: generated-test\n\n"
        "```gherkin\nGiven the table\nWhen it is read\nThen a is 1\n```\n",
    )
    write(
        repo_root / "specs" / "components" / "qux" / "interface" / "library.md",
        "# Library\n\nNothing callable.\n",
    )
    write(repo_root / "gen" / "qux" / "qux.py", "")
    write(repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py", fake_assembler_source())
    write(repo_root / "gen" / "test-probe" / "test_probe.py", FAKE_PROBE)

    if with_assets:
        write(repo_root / "gen" / "qux" / "data" / "table.txt", "a=1\nb=2\n")
        write(repo_root / "specs" / "architecture" / "asset-kind-fake.md", "# Fake asset kind\n\nAny text.\n")
        write(repo_root / "gen" / "kind-fake" / "kind_fake.py", FAKE_ADAPTER)
        body = (
            "def test_table(asset_runner):\n"
            "    run = asset_runner('data/table.txt')\n"
            "    assert run('a', []) == 1\n"
        )
    else:
        body = (
            "def test_ok():\n"
            "    assert 1 + 1 == 2\n"
        )
    content = header_line() + "\n" + body
    write(repo_root / "verification" / "qux" / "generated-test" / "test_ac_qux_001.py", content)
    return content


def make_test_author(log_path, content):
    def test_author(bundle):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("called\n")
        return {
            "model": "stand-in",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "model_call_error": None,
            "file": {"path": "ignored.py", "content": content},
        }
    return test_author


def python_entry(repo_root):
    adapter = Path(verifier_orchestrator.__file__).parents[1] / "kind-python" / "kind_python.py"
    module = load_module(adapter, "kind_python")
    versions = module.provision(Path(repo_root))["versions"]
    return {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": sha_of(adapter),
        "versions": versions,
        "lockfile_sha256": None,
    }


def test_assets_include_declared_fake_kind(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    content = build_fixture(repo_root, with_assets=True)
    log = tmp_path / "author.log"

    report = verifier_orchestrator.verify(
        "comp-qux", repo_root, test_author=make_test_author(log, content)
    )

    expected = [
        python_entry(repo_root),
        {
            "kind": "fake",
            "path": "data/table.txt",
            "definition_sha256": sha_of(repo_root / "specs" / "architecture" / "asset-kind-fake.md"),
            "adapter_sha256": sha_of(repo_root / "gen" / "kind-fake" / "kind_fake.py"),
            "versions": {"fake": "1.0"},
            "lockfile_sha256": None,
        },
    ]
    assert field(report, "assets") == expected


def test_assets_only_python_when_none_declared(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    content = build_fixture(repo_root, with_assets=False)
    log = tmp_path / "author.log"

    report = verifier_orchestrator.verify(
        "comp-qux", repo_root, test_author=make_test_author(log, content)
    )

    assert field(report, "assets") == [python_entry(repo_root)]