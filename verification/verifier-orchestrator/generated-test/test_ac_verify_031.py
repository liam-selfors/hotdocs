# hotdocs-criterion: sha256:fa9ec2428aa7b0af43b2a011c5ff5f6f62ec6287232cb1ecd9f64c6b1c79b865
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


def as_plain(entry):
    if isinstance(entry, dict):
        return entry
    if hasattr(entry, "to_dict"):
        return entry.to_dict()
    return dict(vars(entry))


def sha_of_file(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


BUNDLE = {
    "component_id": "comp-qux",
    "criterion_id": "AC-QUX-001",
    "covers": "R-QUX-001",
    "criterion_text": "Given the qux module When it is imported Then it exists",
    "requirement_text": "R-QUX-001 The qux module MUST exist.",
    "interface": "# Library\n\nThe module qux defines no functions.",
    "glossary": "",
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


ASSEMBLER_SOURCE = (
    "import json\n"
    "BUNDLE = json.loads(" + repr(json.dumps(BUNDLE)) + ")\n"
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
    "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
    "\n"
    "\n"
    "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
    "    return _Report()\n"
)

FAKE_KIND_SOURCE = (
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
    "    path = Path(asset_file)\n"
    "    lines = path.read_text().splitlines()\n"
    "    index = int(site['description'].split(':')[0]) - 1\n"
    "    key, value = lines[index].split('=')\n"
    "    lines[index] = key + '=' + str(int(value) + 1)\n"
    "    path.write_text('\\n'.join(lines) + '\\n')\n"
)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def build_fixture(repo_root, with_assets):
    comp = repo_root / "specs" / "components" / "qux"
    frontmatter = (
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [qux-team]\n"
        "depends_on: []\n"
        "realizes: [P-QUX]\n"
    )
    if with_assets:
        frontmatter += "assets: [fake:data/table.txt]\n"
    frontmatter += "---\n"
    write(comp / "component.md", frontmatter + "\n# Qux\n\nA qux component.\n")
    write(
        repo_root / "specs" / "product" / "qux.md",
        "---\nid: P-QUX\ntitle: Qux capability\nstatus: draft\nowners: [qux-team]\n---\n\n# Qux capability\n\nQux exists.\n",
    )
    write(comp / "requirements" / "R-QUX-001.md", "# R-QUX-001\n\n**R-QUX-001** — The qux module MUST exist.\n")
    write(comp / "interface" / "library.md", "# Library\n\nThe module qux defines no functions.\n")
    write(
        comp / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n\nCovers: R-QUX-001\nKind: generated-test\n\n"
        "```gherkin\nGiven the qux module\nWhen it is imported\nThen it exists\n```\n",
    )
    write(repo_root / "gen" / "qux" / "qux.py", "")
    write(repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py", ASSEMBLER_SOURCE)
    write(repo_root / "gen" / "test-probe" / "test_probe.py", PROBE_SOURCE)
    if with_assets:
        write(repo_root / "gen" / "qux" / "data" / "table.txt", "a=1\nb=2\n")
        write(repo_root / "specs" / "architecture" / "asset-kind-fake.md", "# Fake asset kind\n\nA fake kind.\n")
        write(repo_root / "gen" / "kind-fake" / "kind_fake.py", FAKE_KIND_SOURCE)
    write(
        repo_root / "verification" / "qux" / "generated-test" / "test_ac_qux_001.py",
        header_line() + "\n\n\ndef test_qux_present():\n    assert True\n",
    )


def make_test_author(log_path):
    def test_author(bundle):
        with open(log_path, "a") as handle:
            handle.write("called\n")
        return {
            "model": "fake-model",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "model_call_error": None,
            "file": {
                "path": "verification/qux/generated-test/test_ac_qux_001.py",
                "content": "def test_qux_present():\n    assert True\n",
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
        "adapter_sha256": sha_of_file(adapter),
        "versions": versions,
        "lockfile_sha256": None,
    }


def test_assets_with_declared_fake_kind(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root, with_assets=True)
    log_path = tmp_path / "author.log"

    report = verifier_orchestrator.verify("comp-qux", repo_root, test_author=make_test_author(log_path))

    expected = [
        python_entry(repo_root),
        {
            "kind": "fake",
            "path": "data/table.txt",
            "definition_sha256": sha_of_file(repo_root / "specs" / "architecture" / "asset-kind-fake.md"),
            "adapter_sha256": sha_of_file(repo_root / "gen" / "kind-fake" / "kind_fake.py"),
            "versions": {"fake": "1.0"},
            "lockfile_sha256": None,
        },
    ]
    assets = [as_plain(entry) for entry in field(report, "assets")]
    assert assets == expected


def test_assets_with_no_declared_assets(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root, with_assets=False)
    log_path = tmp_path / "author.log"

    report = verifier_orchestrator.verify("comp-qux", repo_root, test_author=make_test_author(log_path))

    assets = [as_plain(entry) for entry in field(report, "assets")]
    assert assets == [python_entry(repo_root)]