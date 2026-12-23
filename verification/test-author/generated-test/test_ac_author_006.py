# hotdocs-criterion: sha256:d9889cb71ef9a2f4120e90e18cb47e5e3921367235a147affe92d18b0ce3c005
import re
from pathlib import Path

import test_author


COMPONENT_ID = "comp-widget-maker"
SLUG = "widget-maker"
CRITERION_ID = "AC-WIDGET-MAKER-001"
EXPECTED_FILENAME = "test_ac_widget_maker_001.py"
EXPECTED_REL = "verification/" + SLUG + "/generated-test/" + EXPECTED_FILENAME

MOCK_TEST_BODY = (
    "import widget_maker\n"
    "\n"
    "\n"
    "def test_widget_maker_runs():\n"
    "    assert widget_maker.make_widget() is not None\n"
)

COMPILED_SENTINEL = "# criterion-compiler output, must stay untouched\n"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def body(content):
    first, _, rest = content.partition("\n")
    return rest if first.startswith("# hotdocs-criterion:") else content


def _write_probe_stand_in(repo_root, log_path):
    probe_dir = repo_root / "gen" / "test-probe"
    probe_dir.mkdir(parents=True, exist_ok=True)
    source = (
        "class _Report:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "        self.tests_run = 1\n"
        "        self.tests_reached = 1\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {\n"
        "            'ok': self.ok,\n"
        "            'findings': list(self.findings),\n"
        "            'tests_run': self.tests_run,\n"
        "            'tests_reached': self.tests_reached,\n"
        "        }\n"
        "\n"
        "\n"
        "GATE_VERSION = 'test-probe@1.6.0'\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    with open(" + repr(str(log_path)) + ", 'a', encoding='utf-8') as fh:\n"
        "        fh.write('probe\\n')\n"
        "    return _Report()\n"
    )
    (probe_dir / "test_probe.py").write_text(source, encoding="utf-8")


def _mock_backend(prompt, model, **params):
    nonce = re.findall(r"-----BEGIN FILE ([0-9a-f]{32})-----", prompt)[-1]
    text = (
        "-----BEGIN FILE " + nonce + "-----\n"
        + MOCK_TEST_BODY
        + "\n-----END FILE " + nonce + "-----"
    )
    return {
        "text": text,
        "model": model,
        "backend": "mock",
        "model_call_error": None,
    }


def _bundle():
    return {
        "component_id": COMPONENT_ID,
        "criterion_id": CRITERION_ID,
        "covers": "R-WIDGET-MAKER-001",
        "criterion_text": "Given a widget\nWhen it is made\nThen it exists",
        "requirement_text": "R-WIDGET-MAKER-001 - make_widget MUST return a widget.",
        "interface": "make_widget() -> Widget",
        "glossary": "",
        "dependency_interfaces": {},
    }


def _files_under(root):
    if not root.exists():
        return set()
    return {
        p.relative_to(root).as_posix()
        for p in root.rglob("*")
        if p.is_file()
        and "__pycache__" not in p.parts
        and p.suffix != ".pyc"
    }


def test_written_file_is_only_under_verification_generated_test(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    monkeypatch.chdir(repo_root)

    log_path = tmp_path / "probe_calls.log"
    _write_probe_stand_in(repo_root, log_path)

    # Plant criterion-compiler's own output for the same criterion.
    compiled_dir = repo_root / "verification" / SLUG / "compiled"
    compiled_dir.mkdir(parents=True)
    compiled_file = compiled_dir / EXPECTED_FILENAME
    compiled_file.write_text(COMPILED_SENTINEL, encoding="utf-8")

    gen_before = _files_under(repo_root / "gen")
    compiled_before = _files_under(compiled_dir)

    result = test_author.author_test(
        _bundle(), "mock", 0, repo_root=repo_root, llm_backend=_mock_backend
    )

    # A successful call.
    assert field(result, "model_call_error") is None
    file_entry = field(result, "file")
    assert file_entry is not None
    assert log_path.read_text(encoding="utf-8").count("probe\n") >= 1

    path_str = file_entry["path"] if isinstance(file_entry, dict) else getattr(file_entry, "path")
    content = file_entry["content"] if isinstance(file_entry, dict) else getattr(file_entry, "content")

    # The reported path: exactly verification/<slug>/generated-test/<criterion test filename>.
    rel = Path(path_str)
    assert not rel.is_absolute()
    assert rel.as_posix() == EXPECTED_REL
    assert rel.parts == ("verification", SLUG, "generated-test", EXPECTED_FILENAME)
    assert rel.parts[0] != "gen"
    assert "compiled" not in rel.parts

    # The file actually written lies under verification/<slug>/generated-test/.
    written = repo_root / rel
    assert written.is_file()
    generated_dir = (repo_root / "verification" / SLUG / "generated-test").resolve()
    assert written.resolve().parent == generated_dir
    assert written.read_text(encoding="utf-8") == content
    assert body(content) == MOCK_TEST_BODY

    # Not under gen/: gen/ holds nothing new.
    gen_root = (repo_root / "gen").resolve()
    assert gen_root not in written.resolve().parents
    assert _files_under(repo_root / "gen") == gen_before

    # Not in criterion-compiler's output directory, which is left untouched.
    assert compiled_dir.resolve() not in written.resolve().parents
    assert _files_under(compiled_dir) == compiled_before
    assert compiled_file.read_text(encoding="utf-8") == COMPILED_SENTINEL

    # Under verification/, only the planted compiled file and the generated test exist.
    assert _files_under(repo_root / "verification") == {
        SLUG + "/compiled/" + EXPECTED_FILENAME,
        SLUG + "/generated-test/" + EXPECTED_FILENAME,
    }