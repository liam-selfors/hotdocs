# hotdocs-criterion: sha256:6d2d5de32180e89304ca47f1223dfbe9bb6e5eaa8383defdef78b8e363171036
import hashlib
import json
from pathlib import Path

import provenance_checker


H = "sha256:" + "1" * 64
H_OTHER = "sha256:" + "2" * 64
PK = "sha256:" + "a" * 64


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _sha(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _plant_python_adapter(repo_root):
    src = (
        "KIND = 'python'\n"
        "\n"
        "def guidance():\n"
        "    return {'generator': '', 'test_author': ''}\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {'ok': True, 'reason': '', 'versions': {'python': '3.12.4', 'packages': "
        + repr(PK)
        + "}, 'lockfile_sha256': None, 'interpreter': '/fake/python'}\n"
    )
    path = repo_root / "gen" / "kind-python" / "kind_python.py"
    _write(path, src)
    return _sha(path)


def _plant_assembler(repo_root, log_path, returned_hash):
    src = (
        "from pathlib import Path\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "RETURNED_HASH = " + repr(returned_hash) + "\n"
        "\n"
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "class _Bundle:\n"
        "    def __init__(self, component_id):\n"
        "        self.component_id = component_id\n"
        "        self.spec_bundle_hash = RETURNED_HASH\n"
        "        self.spec = ''\n"
        "        self.interface = ''\n"
        "        self.constraints = ''\n"
        "        self.dependency_interfaces = {}\n"
        "        self.dependency_context = {}\n"
        "        self.dependency_usage = {}\n"
        "        self.vars = {}\n"
        "        self.glossary = ''\n"
        "        self.hint_code = None\n"
        "        self.spec_bundle_parts = {}\n"
        "    def __getitem__(self, key):\n"
        "        return getattr(self, key)\n"
        "    def get(self, key, default=None):\n"
        "        return getattr(self, key, default)\n"
        "\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write('assemble ' + str(component_id) + '\\n')\n"
        "    return _Bundle(component_id)\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write('assemble_criterion ' + str(component_id) + '\\n')\n"
        "    raise PreconditionFailure('stand-in')\n"
    )
    _write(repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py", src)


def _manifest(python_entry):
    return {
        "spec_bundle_hash": H,
        "spec_bundle_parts": None,
        "model_pin": "claude-sonnet-5",
        "prompt_version": "v1",
        "retry_feedback": None,
        "generation": {
            "mode": "single",
            "generator_version": "generator@3.0.0+v11",
            "transcript_sha256": None,
            "turns": 1,
            "tool_calls": 0,
            "isolation": None,
        },
        "attempts": 1,
        "attempt_history": [],
        "pipeline_version": "v1",
        "gate_versions": {},
        "provenance_hit": False,
        "generated_at": "2026-01-01T00:00:00Z",
        "verification_run_id": "foo-attempt-1",
        "verification_report": {"criteria": []},
        "license_scan": {},
        "secret_scan": {},
        "assets": [python_entry],
        "drivers": [],
        "code_files": {},
    }


def _build_repo(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Foo\n",
    )
    pa = _plant_python_adapter(repo_root)
    python_entry = {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": pa,
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
    }
    text = json.dumps(_manifest(python_entry), indent=2)
    _write(repo_root / "gen" / "foo" / ".provenance.json", text)
    _write(repo_root / "verification" / "foo" / ".provenance.json", text)
    return repo_root


def _log_lines(log_path):
    if not log_path.exists():
        return []
    return [line for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_caller_supplied_hash_matching_manifest_hits_even_if_assembler_would_say_otherwise(tmp_path):
    repo_root = _build_repo(tmp_path)
    log_path = tmp_path / "assemble.log"
    # If the checker computed its own hash, it would get H_OTHER and miss.
    _plant_assembler(repo_root, log_path, H_OTHER)

    result = provenance_checker.check_provenance("comp-foo", H, {}, repo_root)

    assert field(result, "hit") is True, field(result, "reason")
    assert field(result, "reason") is None
    assert _log_lines(log_path) == []


def test_caller_supplied_hash_differing_from_manifest_misses_even_if_assembler_would_match(tmp_path):
    repo_root = _build_repo(tmp_path)
    log_path = tmp_path / "assemble.log"
    # If the checker computed its own hash, it would get H and hit.
    _plant_assembler(repo_root, log_path, H)

    result = provenance_checker.check_provenance("comp-foo", H_OTHER, {}, repo_root)

    assert field(result, "hit") is False
    assert field(result, "reason") == "spec_bundle_hash differs"
    assert field(result, "verification_report") is None
    assert field(result, "license_scan") is None
    assert field(result, "secret_scan") is None
    assert _log_lines(log_path) == []