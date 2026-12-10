# hotdocs-criterion: sha256:f8b1ea1a2ca6ee97f389bf742445cbe8dfcb57fc574ea8d2c3c44a1e27111f71
import hashlib
import json
from pathlib import Path

import verifier_orchestrator


COMPONENT_ID = "comp-qux"
SLUG = "qux"
CRITERION_ID = "AC-QUX-001"
REQUIREMENT_ID = "R-QUX-001"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


CRITERION_TEXT = (
    "Given the declared fake asset data/table.txt\n"
    "When its runner is called with entry b\n"
    "Then it returns 2"
)

REQUIREMENT_TEXT = (
    "**R-QUX-001** - The component ships data/table.txt, whose entry b is 2."
)

INTERFACE_TEXT = (
    "# Library\n\n"
    "The component ships the asset data/table.txt."
)

GLOSSARY_TEXT = "# Glossary\n\n- **Qux** - a fixture component."

TESTING_TEXT = ""


def bundle_dict():
    return {
        "component_id": COMPONENT_ID,
        "criterion_id": CRITERION_ID,
        "covers": REQUIREMENT_ID,
        "criterion_text": CRITERION_TEXT,
        "requirement_text": REQUIREMENT_TEXT,
        "interface": INTERFACE_TEXT,
        "glossary": GLOSSARY_TEXT,
        "dependency_interfaces": {},
        "testing": TESTING_TEXT,
    }


def header_line():
    bundle = bundle_dict()
    payload = json.dumps(
        {k: bundle[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    return "# hotdocs-criterion: sha256:" + digest


def generated_test_body():
    return (
        "import pytest\n"
        "\n"
        "\n"
        "def test_table_asset(asset_runner):\n"
        "    assert asset_runner(\"data/table.txt\")(\"b\", []) == 2\n"
        "    with pytest.raises(KeyError):\n"
        "        asset_runner(\"data/other.txt\")\n"
    )


def generated_test_source():
    return header_line() + "\n" + generated_test_body()


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_fixture(repo_root, probe_log, author_log):
    # Product capability so the unsealed component's realizes resolves.
    write(
        repo_root / "specs" / "product" / "qux-capability.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [team-qux]\n"
        "---\n"
        "# Qux capability\n"
        "\n"
        "The qux component ships a table asset.\n",
    )

    write(repo_root / "specs" / "glossary.md", GLOSSARY_TEXT + "\n")

    comp_dir = repo_root / "specs" / "components" / SLUG
    write(
        comp_dir / "component.md",
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [team-qux]\n"
        "depends_on: []\n"
        "realizes: [P-QUX]\n"
        "assets: [fake:data/table.txt]\n"
        "---\n"
        "# Qux\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Ships a table asset.\n",
    )
    write(comp_dir / "constraints.md", "# Constraints\n\nNone.\n")
    write(
        comp_dir / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n\n" + REQUIREMENT_TEXT + "\n",
    )
    write(comp_dir / "interface" / "library.md", INTERFACE_TEXT + "\n")
    write(
        comp_dir / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n"
        "\n"
        "Covers: R-QUX-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        + CRITERION_TEXT
        + "\n```\n",
    )

    # Code under test: an empty module plus the declared asset.
    write(repo_root / "gen" / SLUG / "qux.py", "")
    write(repo_root / "gen" / SLUG / "data" / "table.txt", "a=1\nb=2\n")

    # The fake asset kind: definition and adapter.
    write(
        repo_root / "specs" / "architecture" / "asset-kind-fake.md",
        "# Asset kind: fake\n\nA fake kind for tests.\n",
    )
    write(
        repo_root / "gen" / "kind-fake" / "kind_fake.py",
        "from pathlib import Path\n"
        "\n"
        "KIND = " + repr("fake") + "\n"
        "\n"
        "\n"
        "def layout_errors(*args, **kwargs):\n"
        "    return []\n"
        "\n"
        "\n"
        "def surface(*args, **kwargs):\n"
        "    return " + repr({"names": []}) + "\n"
        "\n"
        "\n"
        "def guidance(*args, **kwargs):\n"
        "    return " + repr({"generator": "Fake generator text.", "test_author": "Fake test text."}) + "\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return " + repr({"ok": True, "reason": "", "versions": {"fake": "1.0"}, "lockfile_sha256": None}) + "\n"
        "\n"
        "\n"
        "def asset_runner(asset_file):\n"
        "    path = Path(asset_file)\n"
        "\n"
        "    def run(entry, args):\n"
        "        prefix = entry + '='\n"
        "        for line in path.read_text().splitlines():\n"
        "            if line.startswith(prefix):\n"
        "                return int(line[len(prefix):])\n"
        "        raise KeyError(entry)\n"
        "\n"
        "    return run\n"
        "\n"
        "\n"
        "def strength_sites(asset_file):\n"
        "    return " + repr([{"description": "1: a"}, {"description": "2: b"}]) + "\n"
        "\n"
        "\n"
        "def apply_site(asset_file, site):\n"
        "    path = Path(asset_file)\n"
        "    lines = path.read_text().splitlines()\n"
        "    index = int(site['description'].split(':')[0]) - 1\n"
        "    key, value = lines[index].split('=', 1)\n"
        "    lines[index] = key + '=' + str(int(value) + 1)\n"
        "    path.write_text('\\n'.join(lines) + '\\n')\n",
    )

    # spec-bundle-assembler stand-in with a known criterion bundle.
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "BUNDLE = " + repr(bundle_dict()) + "\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return dict(BUNDLE)\n",
    )

    # test-probe stand-in: records each call's keyword arguments, returns ok True.
    write(
        repo_root / "gen" / "test-probe" / "test_probe.py",
        "import json\n"
        "\n"
        "LOG = " + repr(str(probe_log)) + "\n"
        "\n"
        "\n"
        "class _ProbeReport:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    with open(LOG, 'a', encoding='utf-8') as handle:\n"
        "        handle.write(json.dumps(kwargs, default=str, sort_keys=True) + '\\n')\n"
        "    return _ProbeReport()\n",
    )

    # The one cached generated test, with its correct header.
    write(
        repo_root / "verification" / SLUG / "generated-test" / "test_ac_qux_001.py",
        generated_test_source(),
    )


def make_test_author(author_log):
    def test_author(bundle):
        with open(author_log, "a", encoding="utf-8") as handle:
            handle.write("called\n")
        return {
            "model": "fake-model",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "model_call_error": None,
            "file": {
                "path": "verification/qux/generated-test/test_ac_qux_001.py",
                "content": generated_test_source(),
            },
        }

    return test_author


def find_criterion(report):
    criteria = field(report, "criteria")
    matches = [c for c in criteria if field(c, "id") == CRITERION_ID]
    assert len(matches) == 1, "criteria: " + repr(criteria)
    return matches[0]


def run_verify(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    probe_log = tmp_path / "probe_calls.log"
    author_log = tmp_path / "author_calls.log"
    build_fixture(repo_root, probe_log, author_log)
    report = verifier_orchestrator.verify(
        COMPONENT_ID, repo_root, judge=None, test_author=make_test_author(author_log)
    )
    return report, probe_log


def test_cached_asset_test_criterion_passes(tmp_path):
    report, _ = run_verify(tmp_path)
    criterion = find_criterion(report)
    assert field(criterion, "result") == "pass", "criterion: " + repr(criterion)


def test_probe_calls_receive_declared_asset_paths(tmp_path):
    report, probe_log = run_verify(tmp_path)
    assert probe_log.is_file(), "test-probe stand-in was never called"
    lines = [line for line in probe_log.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert lines, "test-probe stand-in recorded no calls"
    for line in lines:
        kwargs = json.loads(line)
        assert "assets" in kwargs, "probe call without assets keyword: " + repr(kwargs)
        assert list(kwargs["assets"]) == ["data/table.txt"], "probe call kwargs: " + repr(kwargs)