# hotdocs-criterion: sha256:270dcac9e98c8e8fa369b8cb0b3fd4c964dafd7620a8bbbf7e5931702ee3c743
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import verifier_orchestrator


def load_module(path, module_name):
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def sha256_prefixed(data):
    return "sha256:" + hashlib.sha256(data).hexdigest()


BUNDLE = {
    "component_id": "comp-qux",
    "criterion_id": "AC-QUX-001",
    "covers": "R-QUX-001",
    "criterion_text": "Given the table\nWhen it is read\nThen a is 1",
    "requirement_text": "**R-QUX-001** - The table MUST hold a=1.",
    "interface": "# Library\n\nThe module qux holds the table.",
    "glossary": "# Glossary\n\nNothing here.",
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
    ).encode("utf-8")
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(payload).hexdigest()


PASSING_TEST_BODY = (
    "def test_passes():\n"
    "    assert 1 + 1 == 2\n"
)


ASSEMBLER_SOURCE = (
    "BUNDLE = " + repr(BUNDLE) + "\n"
    "\n"
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    return dict(BUNDLE)\n"
)


PROBE_SOURCE = (
    "class _Report:\n"
    "    def __init__(self):\n"
    "        self.ok = True\n"
    "        self.findings = []\n"
    "\n"
    "    def to_dict(self):\n"
    "        return {'ok': True, 'findings': []}\n"
    "\n"
    "\n"
    "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
    "    return _Report()\n"
)


FAKE_ADAPTER_SOURCE = (
    "from pathlib import Path\n"
    "\n"
    "KIND = 'fake'\n"
    "\n"
    "\n"
    "def layout_errors(*args, **kwargs):\n"
    "    return []\n"
    "\n"
    "\n"
    "def surface(*args, **kwargs):\n"
    "    return {'names': []}\n"
    "\n"
    "\n"
    "def guidance():\n"
    "    return {'generator': 'Fake generator text.', 'test_author': 'Fake test text.'}\n"
    "\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {'ok': True, 'reason': '', 'versions': {'fake': '1.0'}, 'lockfile_sha256': None}\n"
    "\n"
    "\n"
    "def asset_runner(asset_file):\n"
    "    def run(entry, args):\n"
    "        for line in Path(asset_file).read_text().splitlines():\n"
    "            if line.startswith(entry + '='):\n"
    "                return int(line[len(entry) + 1:])\n"
    "        raise KeyError(entry)\n"
    "    return run\n"
    "\n"
    "\n"
    "def strength_sites(asset_file):\n"
    "    return [{'description': '1: a'}, {'description': '2: b'}]\n"
    "\n"
    "\n"
    "def apply_site(asset_file, site):\n"
    "    n = int(site['description'].split(':')[0])\n"
    "    lines = Path(asset_file).read_text().splitlines()\n"
    "    key, value = lines[n - 1].split('=', 1)\n"
    "    lines[n - 1] = key + '=' + str(int(value) + 1)\n"
    "    Path(asset_file).write_text('\\n'.join(lines) + '\\n')\n"
)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_fixture(repo_root, with_assets):
    write(repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py", ASSEMBLER_SOURCE)
    write(repo_root / "gen" / "test-probe" / "test_probe.py", PROBE_SOURCE)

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
        write(repo_root / "specs" / "architecture" / "asset-kind-fake.md", "# Fake kind\n\nA fake asset kind.\n")
        write(repo_root / "gen" / "kind-fake" / "kind_fake.py", FAKE_ADAPTER_SOURCE)
        write(repo_root / "gen" / "qux" / "data" / "table.txt", "a=1\nb=2\n")
    frontmatter += "---\n\n# Qux\n\nThe qux component holds a table.\n"

    comp = repo_root / "specs" / "components" / "qux"
    write(comp / "component.md", frontmatter)
    write(comp / "requirements" / "R-QUX-001.md",
          "# R-QUX-001\n\n**R-QUX-001** - The table MUST hold a=1.\n")
    write(comp / "interface" / "library.md",
          "# Library\n\nThe module qux holds the table.\n")
    write(comp / "acceptance" / "AC-QUX-001.md",
          "# AC-QUX-001\n\n"
          "Covers: R-QUX-001\n"
          "Kind: generated-test\n\n"
          "```gherkin\n"
          "Given the table\n"
          "When it is read\n"
          "Then a is 1\n"
          "```\n")
    write(repo_root / "specs" / "product" / "P-QUX.md",
          "---\n"
          "id: P-QUX\n"
          "title: Qux capability\n"
          "status: draft\n"
          "owners: [qux-team]\n"
          "---\n\n"
          "# P-QUX\n\nThe qux capability.\n")
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\nNothing here.\n")

    write(repo_root / "gen" / "qux" / "qux.py", "")

    write(repo_root / "verification" / "qux" / "generated-test" / "test_ac_qux_001.py",
          header_line() + "\n" + PASSING_TEST_BODY)


def make_test_author(log_path):
    def test_author(bundle):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("called\n")
        return {
            "model": "stand-in",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "model_call_error": None,
            "file": {
                "path": "verification/qux/generated-test/test_ac_qux_001.py",
                "content": header_line() + "\n" + PASSING_TEST_BODY,
            },
        }
    return test_author


def python_entry(repo_root):
    adapter = Path(verifier_orchestrator.__file__).parents[1] / "kind-python" / "kind_python.py"
    module = load_module(adapter, "kind_python")
    versions = module.provision(repo_root)["versions"]
    return {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": sha256_prefixed(adapter.read_bytes()),
        "versions": versions,
        "lockfile_sha256": None,
    }


def test_assets_include_python_then_declared_fake(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root, with_assets=True)

    report = verifier_orchestrator.verify(
        "comp-qux", repo_root, test_author=make_test_author(tmp_path / "author.log")
    )

    p = python_entry(repo_root)
    d = sha256_prefixed((repo_root / "specs" / "architecture" / "asset-kind-fake.md").read_bytes())
    a = sha256_prefixed((repo_root / "gen" / "kind-fake" / "kind_fake.py").read_bytes())
    expected = [
        p,
        {
            "kind": "fake",
            "path": "data/table.txt",
            "definition_sha256": d,
            "adapter_sha256": a,
            "versions": {"fake": "1.0"},
            "lockfile_sha256": None,
        },
    ]
    assert field(report, "assets") == expected


def test_assets_only_python_when_none_declared(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root, with_assets=False)

    report = verifier_orchestrator.verify(
        "comp-qux", repo_root, test_author=make_test_author(tmp_path / "author.log")
    )

    assert field(report, "assets") == [python_entry(repo_root)]