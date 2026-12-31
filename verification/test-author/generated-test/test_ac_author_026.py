# hotdocs-criterion: sha256:25180218c3a4cba48b7ad7d98e9a255514597fb25eb00a016b39b5bc6b1ce7f2
import re

import test_author


PROBE_PATH_PARTS = ("gen", "test-probe", "test_probe.py")


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def plant_probe(repo_root, log_path):
    probe_dir = repo_root / "gen" / "test-probe"
    probe_dir.mkdir(parents=True, exist_ok=True)
    source = (
        "class _Report:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': self.findings}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    with open(" + repr(str(log_path)) + ", 'a') as fh:\n"
        "        fh.write(repr(module_name) + '\\n')\n"
        "    return _Report()\n"
    )
    (probe_dir / "test_probe.py").write_text(source)


def make_mock(prompts):
    def backend(*args, **kwargs):
        prompt = args[0]
        model = args[1]
        prompts.append(prompt)
        nonce = re.findall(r"-----BEGIN FILE ([0-9a-f]{32})-----", prompt)[-1]
        text = (
            "-----BEGIN FILE " + nonce + "-----\n"
            "def test_placeholder():\n    assert True\n"
            "-----END FILE " + nonce + "-----"
        )
        return {
            "text": text,
            "model": model,
            "backend": "mock",
            "model_call_error": None,
        }

    return backend


def run_author(tmp_path, monkeypatch, name, bundle):
    repo_root = tmp_path / name
    repo_root.mkdir()
    log_path = tmp_path / (name + "-probe.log")
    plant_probe(repo_root, log_path)
    monkeypatch.chdir(repo_root)
    prompts = []
    result = test_author.author_test(
        bundle, "mock", 0, repo_root=repo_root, llm_backend=make_mock(prompts)
    )
    assert field(result, "model_call_error") is None
    assert prompts, "the mock model was never called"
    return prompts


def test_module_names_replace_derived_name(tmp_path, monkeypatch):
    bundle = {
        "component_id": "capabilities/P-SLUGS",
        "criterion_id": "AC-SLUGS-001",
        "covers": "R-SLUGS-001",
        "criterion_text": "Given a title When slugged Then a slug results",
        "requirement_text": "R-SLUGS-001 Titles become slugs.",
        "interface": "slugify(text: str) -> str",
        "glossary": "",
        "dependency_interfaces": {},
        "module_names": ["slugify", "url_tools"],
    }
    prompts = run_author(tmp_path, monkeypatch, "scenario1", bundle)
    for prompt in prompts:
        assert "import slugify" in prompt
        assert "import url_tools" in prompt
        assert "import capabilities" not in prompt


def test_empty_module_names_uses_derived_name(tmp_path, monkeypatch):
    bundle = {
        "component_id": "comp-semver",
        "criterion_id": "AC-SEMVER-001",
        "covers": "R-SEMVER-001",
        "criterion_text": "Given a version When parsed Then parts result",
        "requirement_text": "R-SEMVER-001 Versions parse.",
        "interface": "parse(version: str) -> dict",
        "glossary": "",
        "dependency_interfaces": {},
        "module_names": [],
    }
    prompts = run_author(tmp_path, monkeypatch, "scenario2", bundle)
    for prompt in prompts:
        assert "import semver" in prompt