# hotdocs-criterion: sha256:6777f3be79480c788fa24d7c24752548e89f18eb57d5f3d87f84fcdf6d5a0ac6
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import verifier_orchestrator


ASSET_KEYS = ("kind", "path", "definition_sha256", "adapter_sha256", "versions", "lockfile_sha256")

BUNDLE_TEXT = {
    "criterion_text": "Given qux\nWhen it runs\nThen it passes",
    "requirement_text": "**R-QUX-001** - Qux MUST exist.",
    "interface": "# Library\n\nNo callables.",
    "glossary": "# Glossary",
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


def sha_of(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def bundle_header():
    payload = json.dumps(
        {k: BUNDLE_TEXT[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def assembler_source():
    return (
        "BUNDLE_TEXT = " + repr(BUNDLE_TEXT) + "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    bundle = {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': 'R-QUX-001',\n"
        "        'dependency_interfaces': {},\n"
        "        'fixtures': {},\n"
        "    }\n"
        "    bundle.update(BUNDLE_TEXT)\n"
        "    return bundle\n"
    )


def probe_source():
    return (
        "class ProbeReport:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    return ProbeReport()\n"
    )


def fake_kind_source():
    return (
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
        "    asset_file = Path(asset_file)\n"
        "\n"
        "    def run(entry, args):\n"
        "        for line in asset_file.read_text().splitlines():\n"
        "            if line.startswith(entry + '='):\n"
        "                return int(line[len(entry) + 1:])\n"
        "        raise KeyError(entry)\n"
        "\n"
        "    return run\n"
        "\n"
        "\n"
        "def strength_sites(asset_file):\n"
        "    return [{'description': '1: a'}, {'description': '2: b'}]\n"
        "\n"
        "\n"
        "def apply_site(asset_file, site):\n"
        "    asset_file = Path(asset_file)\n"
        "    number = int(site['description'].split(':')[0])\n"
        "    lines = asset_file.read_text().splitlines()\n"
        "    key, value = lines[number - 1].split('=')\n"
        "    lines[number - 1] = key + '=' + str(int(value) + 1)\n"
        "    asset_file.write_text('\\n'.join(lines) + '\\n')\n"
    )


def passing_test_source():
    return (
        bundle_header() + "\n"
        "\n"
        "\n"
        "def test_passes():\n"
        "    assert 1 == 1\n"
    )


def build_fixture(repo_root, with_assets):
    repo_root = Path(repo_root)
    frontmatter = (
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [team]\n"
        "depends_on: []\n"
        "realizes: [P-QUX]\n"
    )
    if with_assets:
        frontmatter += "assets: [fake:data/table.txt]\n"
    frontmatter += "---\n"
    write(
        repo_root / "specs/components/qux/component.md",
        frontmatter + "\n# Qux\n\n## Purpose\n\nA qux fixture.\n",
    )
    write(
        repo_root / "specs/product/qux.md",
        "---\nid: P-QUX\ntitle: Qux capability\nstatus: draft\nowners: [team]\n---\n\n"
        "# Qux capability\n\nQux exists.\n",
    )
    write(
        repo_root / "specs/components/qux/requirements/R-QUX-001.md",
        "# R-QUX-001\n\n**R-QUX-001** - Qux MUST exist.\n",
    )
    write(
        repo_root / "specs/components/qux/acceptance/AC-QUX-001.md",
        "# AC-QUX-001\n\nCovers: R-QUX-001\nKind: generated-test\n\n"
        "```gherkin\nGiven qux\nWhen it runs\nThen it passes\n```\n",
    )
    write(repo_root / "specs/components/qux/interface/library.md", "# Library\n\nNo callables.\n")
    write(repo_root / "specs/glossary.md", "# Glossary\n")
    write(repo_root / "gen/qux/qux.py", "")
    write(repo_root / "gen/spec-bundle-assembler/spec_bundle_assembler.py", assembler_source())
    write(repo_root / "gen/test-probe/test_probe.py", probe_source())
    write(
        repo_root / "verification/qux/generated-test/test_ac_qux_001.py",
        passing_test_source(),
    )
    if with_assets:
        write(repo_root / "gen/qux/data/table.txt", "a=1\nb=2\n")
        write(repo_root / "specs/architecture/asset-kind-fake.md", "# Fake asset kind\n\nAny text.\n")
        write(repo_root / "gen/kind-fake/kind_fake.py", fake_kind_source())


def make_author(log_path):
    def author(bundle):
        with open(log_path, "a", encoding="utf-8") as handle:
            handle.write("called\n")
        return {
            "model": "stand-in",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "model_call_error": None,
            "file": {"path": "test_ac_qux_001.py", "content": passing_test_source()},
        }

    return author


def python_entry(repo_root):
    adapter = Path(verifier_orchestrator.__file__).parents[1] / "kind-python" / "kind_python.py"
    kind_python = load_module(adapter, "kind_python")
    versions = kind_python.provision(Path(repo_root))["versions"]
    return {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": sha_of(adapter),
        "versions": versions,
        "lockfile_sha256": None,
    }


def normalize_assets(assets):
    out = []
    for entry in assets:
        if isinstance(entry, dict):
            out.append(dict(entry))
        else:
            out.append({k: field(entry, k) for k in ASSET_KEYS})
    return out


def test_declared_fake_asset_is_reported_after_python(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root, with_assets=True)
    log = tmp_path / "author.log"

    report = verifier_orchestrator.verify("comp-qux", repo_root, test_author=make_author(log))

    expected = [
        python_entry(repo_root),
        {
            "kind": "fake",
            "path": "data/table.txt",
            "definition_sha256": sha_of(repo_root / "specs/architecture/asset-kind-fake.md"),
            "adapter_sha256": sha_of(repo_root / "gen/kind-fake/kind_fake.py"),
            "versions": {"fake": "1.0"},
            "lockfile_sha256": None,
        },
    ]
    assert normalize_assets(field(report, "assets")) == expected


def test_no_declared_assets_reports_python_only(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root, with_assets=False)
    log = tmp_path / "author.log"

    report = verifier_orchestrator.verify("comp-qux", repo_root, test_author=make_author(log))

    assert normalize_assets(field(report, "assets")) == [python_entry(repo_root)]