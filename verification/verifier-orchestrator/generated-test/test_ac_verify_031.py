# hotdocs-criterion: sha256:d852fa01a7d282ff87f5aed9cf5e6954266ea6cadf871fbda7aeb8f4ed035bab
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import verifier_orchestrator


COMPONENT_ID = "comp-qux"
SLUG = "qux"
CRITERION_ID = "AC-QUX-001"

BUNDLE = {
    "component_id": "comp-qux",
    "criterion_id": "AC-QUX-001",
    "covers": "R-QUX-001",
    "criterion_text": "Given the qux module\nWhen its test runs\nThen it passes",
    "requirement_text": "**R-QUX-001** - The qux module MUST exist.",
    "interface": "# Library\n\nNo callables.",
    "glossary": "# Glossary",
    "dependency_interfaces": {},
    "testing": "",
}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def load_module(path, module_name):
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def sha_of_bytes(data):
    return "sha256:" + hashlib.sha256(data).hexdigest()


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def header_line():
    keys = ("criterion_text", "requirement_text", "interface", "glossary", "testing")
    payload = json.dumps(
        {k: BUNDLE[k] for k in keys},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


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
    "                return int(line.split('=', 1)[1])\n"
    "        raise KeyError(entry)\n"
    "    return run\n"
    "\n"
    "\n"
    "def strength_sites(asset_file):\n"
    "    return [{'description': '1: a'}, {'description': '2: b'}]\n"
    "\n"
    "\n"
    "def apply_site(asset_file, site):\n"
    "    index = int(site['description'].split(':', 1)[0]) - 1\n"
    "    path = Path(asset_file)\n"
    "    lines = path.read_text().splitlines()\n"
    "    name, value = lines[index].split('=', 1)\n"
    "    lines[index] = name + '=' + str(int(value) + 1)\n"
    "    path.write_text('\\n'.join(lines) + '\\n')\n"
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

ASSEMBLER_SOURCE = (
    "BUNDLE = " + repr(BUNDLE) + "\n"
    "\n"
    "\n"
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    return dict(BUNDLE)\n"
)

CACHED_TEST_BODY = (
    "\n"
    "\n"
    "def test_qux_cached_passes():\n"
    "    assert True\n"
)


def build_fixture(repo_root, with_assets):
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
    frontmatter += "---\n\n# Qux\n\nA fixture component.\n"
    comp = repo_root / "specs" / "components" / SLUG
    write(comp / "component.md", frontmatter)
    write(
        comp / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n\n**R-QUX-001** - The qux module MUST exist.\n",
    )
    write(
        comp / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n\n"
        "Covers: R-QUX-001\n"
        "Kind: generated-test\n\n"
        "```gherkin\n"
        "Given the qux module\n"
        "When its test runs\n"
        "Then it passes\n"
        "```\n",
    )
    write(comp / "interface" / "library.md", "# Library\n\nNo callables.\n")
    write(
        repo_root / "specs" / "product" / "P-QUX.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [qux-team]\n"
        "---\n\n# Qux capability\n\nA fixture capability.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n")

    write(repo_root / "gen" / SLUG / "qux.py", "")
    write(repo_root / "gen" / SLUG / "data" / "table.txt", "a=1\nb=2\n")

    write(repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py", ASSEMBLER_SOURCE)
    write(repo_root / "gen" / "test-probe" / "test_probe.py", PROBE_SOURCE)

    definition = repo_root / "specs" / "architecture" / "asset-kind-fake.md"
    definition.parent.mkdir(parents=True, exist_ok=True)
    definition.write_bytes(b"# Asset kind: fake\n\nA fake kind for tests.\n")
    adapter = repo_root / "gen" / "kind-fake" / "kind_fake.py"
    adapter.parent.mkdir(parents=True, exist_ok=True)
    adapter.write_bytes(FAKE_ADAPTER_SOURCE.encode("utf-8"))

    write(
        repo_root / "verification" / SLUG / "generated-test" / "test_ac_qux_001.py",
        header_line() + CACHED_TEST_BODY,
    )
    return definition, adapter


def python_entry(repo_root):
    path = Path(verifier_orchestrator.__file__).parents[1] / "kind-python" / "kind_python.py"
    module = load_module(path, "kind_python_ac_verify_031_" + str(abs(hash(str(repo_root)))))
    versions = module.provision(repo_root)["versions"]
    return {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": sha_of_bytes(path.read_bytes()),
        "versions": versions,
        "lockfile_sha256": None,
    }


def make_test_author(log_path):
    def test_author(bundle):
        with open(log_path, "a") as fh:
            fh.write("called\n")
        return {
            "model": "fake-model",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "model_call_error": None,
            "file": {
                "path": "verification/qux/generated-test/test_ac_qux_001.py",
                "content": header_line() + CACHED_TEST_BODY,
            },
        }
    return test_author


def normalize(entries):
    out = []
    for e in entries:
        if isinstance(e, dict):
            out.append(e)
        elif hasattr(e, "to_dict"):
            out.append(e.to_dict())
        else:
            out.append(dict(vars(e)))
    return out


def test_declared_fake_asset_is_reported_after_python(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    definition, adapter = build_fixture(repo_root, with_assets=True)
    expected_python = python_entry(repo_root)

    report = verifier_orchestrator.verify(
        COMPONENT_ID, repo_root, test_author=make_test_author(tmp_path / "author.log")
    )

    criteria = field(report, "criteria")
    assert [field(c, "result") for c in criteria] == ["pass"]

    expected = [
        expected_python,
        {
            "kind": "fake",
            "path": "data/table.txt",
            "definition_sha256": sha_of_bytes(definition.read_bytes()),
            "adapter_sha256": sha_of_bytes(adapter.read_bytes()),
            "versions": {"fake": "1.0"},
            "lockfile_sha256": None,
        },
    ]
    assert normalize(field(report, "assets")) == expected


def test_no_declared_assets_reports_only_python(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root, with_assets=False)
    expected_python = python_entry(repo_root)

    report = verifier_orchestrator.verify(
        COMPONENT_ID, repo_root, test_author=make_test_author(tmp_path / "author.log")
    )

    assert normalize(field(report, "assets")) == [expected_python]