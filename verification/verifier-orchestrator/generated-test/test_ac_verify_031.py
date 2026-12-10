# hotdocs-criterion: sha256:690e2cc2bdd0e157dc6532c527faed0d2b854c896acdccb1e038bf8104695ccf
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


def sha_of(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


BUNDLE = {
    "component_id": "comp-qux",
    "criterion_id": "AC-QUX-001",
    "covers": "R-QUX-001",
    "criterion_text": "Given a table When read Then it holds rows",
    "requirement_text": "R-QUX-001 Qux MUST hold a table.",
    "interface": "# Library\n\nbar_value(x)",
    "glossary": "Glossary text.",
    "dependency_interfaces": {},
    "testing": "",
}


def header_line():
    payload = json.dumps(
        {k: BUNDLE[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def cached_test_source():
    return (
        header_line() + "\n"
        + "\n"
        + "def test_qux_passes():\n"
        + "    assert 1 + 1 == 2\n"
    )


def assembler_source():
    return (
        "BUNDLE = " + repr(BUNDLE) + "\n"
        + "\n"
        + "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        + "    return dict(BUNDLE)\n"
    )


def probe_source():
    return (
        "class _Report:\n"
        + "    def __init__(self):\n"
        + "        self.ok = True\n"
        + "        self.findings = []\n"
        + "    def to_dict(self):\n"
        + "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
        + "\n"
        + "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        + "    return _Report()\n"
    )


def fake_adapter_source():
    return (
        "from pathlib import Path\n"
        + "\n"
        + "KIND = 'fake'\n"
        + "\n"
        + "def layout_errors(*args, **kwargs):\n"
        + "    return []\n"
        + "\n"
        + "def surface(*args, **kwargs):\n"
        + "    return {'names': []}\n"
        + "\n"
        + "def guidance():\n"
        + "    return {'generator': 'Fake generator text.', 'test_author': 'Fake test text.'}\n"
        + "\n"
        + "def provision(repo_root):\n"
        + "    return {'ok': True, 'reason': '', 'versions': {'fake': '1.0'}, 'lockfile_sha256': None}\n"
        + "\n"
        + "def asset_runner(asset_file):\n"
        + "    def run(entry, args):\n"
        + "        for line in Path(asset_file).read_text().splitlines():\n"
        + "            key, _, value = line.partition('=')\n"
        + "            if key == entry:\n"
        + "                return int(value)\n"
        + "        raise KeyError(entry)\n"
        + "    return run\n"
        + "\n"
        + "def strength_sites(asset_file):\n"
        + "    return [{'description': '1: a'}, {'description': '2: b'}]\n"
        + "\n"
        + "def apply_site(asset_file, site):\n"
        + "    number = int(site['description'].split(':')[0])\n"
        + "    path = Path(asset_file)\n"
        + "    lines = path.read_text().splitlines()\n"
        + "    key, _, value = lines[number - 1].partition('=')\n"
        + "    lines[number - 1] = key + '=' + str(int(value) + 1)\n"
        + "    path.write_text('\\n'.join(lines) + '\\n')\n"
    )


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def build_fixture(repo_root, with_assets):
    comp = repo_root / "specs" / "components" / "qux"
    front = (
        "---\n"
        + "id: comp-qux\n"
        + "title: Qux\n"
        + "status: draft\n"
        + "owners: [qux-team]\n"
        + "realizes: [P-QUX]\n"
    )
    if with_assets:
        front += "assets: [fake:data/table.txt]\n"
    front += "---\n\n# Qux\n\nQux holds a small table.\n"
    write(comp / "component.md", front)
    write(
        comp / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n\n**R-QUX-001** \u2014 Qux MUST hold a table.\n",
    )
    write(
        comp / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n\nCovers: R-QUX-001\nKind: generated-test\n\n"
        + "```gherkin\nGiven a table\nWhen it is read\nThen it holds rows\n```\n",
    )
    write(comp / "interface" / "library.md", "# Library\n\n```\nbar_value(x)\n```\n")
    write(
        repo_root / "specs" / "product" / "qux.md",
        "---\nid: P-QUX\ntitle: Qux capability\nstatus: draft\nowners: [qux-team]\n---\n\n"
        + "# P-QUX\n\nQux capability.\n\n### CS-QUX-001\n\nCovers: P-QUX\nKind: llm-judge\n\n"
        + "```gherkin\nGiven qux\nWhen used\nThen it works\n```\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\nGlossary text.\n")

    write(repo_root / "gen" / "qux" / "qux.py", "")
    write(repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py", assembler_source())
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source())
    write(
        repo_root / "verification" / "qux" / "generated-test" / "test_ac_qux_001.py",
        cached_test_source(),
    )

    if with_assets:
        write(repo_root / "gen" / "qux" / "data" / "table.txt", "a=1\nb=2\n")
        write(
            repo_root / "specs" / "architecture" / "asset-kind-fake.md",
            "# Fake asset kind\n\nA kind needing no program.\n",
        )
        write(repo_root / "gen" / "kind-fake" / "kind_fake.py", fake_adapter_source())


def python_entry(repo_root):
    adapter_path = Path(verifier_orchestrator.__file__).parents[1] / "kind-python" / "kind_python.py"
    adapter = load_module(adapter_path, "kind_python")
    versions = adapter.provision(repo_root)["versions"]
    return {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": sha_of(adapter_path),
        "versions": versions,
        "lockfile_sha256": None,
    }


def make_test_author(log_path):
    def test_author(bundle):
        with open(log_path, "a") as handle:
            handle.write("called\n")
        return {
            "model": "stand-in",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "model_call_error": None,
            "file": {"path": "test_ac_qux_001.py", "content": cached_test_source()},
        }

    return test_author


def run_verify(repo_root):
    report = verifier_orchestrator.verify(
        "comp-qux", repo_root, test_author=make_test_author(repo_root / "author.log")
    )
    return [as_plain(entry) for entry in field(report, "assets")]


def test_assets_with_declared_fake_kind(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root, with_assets=True)

    P = python_entry(repo_root)
    D = sha_of(repo_root / "specs" / "architecture" / "asset-kind-fake.md")
    A = sha_of(repo_root / "gen" / "kind-fake" / "kind_fake.py")

    assets = run_verify(repo_root)

    assert assets == [
        P,
        {
            "kind": "fake",
            "path": "data/table.txt",
            "definition_sha256": D,
            "adapter_sha256": A,
            "versions": {"fake": "1.0"},
            "lockfile_sha256": None,
        },
    ]


def test_assets_with_no_declared_assets(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root, with_assets=False)

    P = python_entry(repo_root)

    assets = run_verify(repo_root)

    assert assets == [P]