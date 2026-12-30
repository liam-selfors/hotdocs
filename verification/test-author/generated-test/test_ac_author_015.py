# hotdocs-criterion: sha256:8da9f76d3048172cb8aebe12b6570739317a27cc2a436b9564d66198cb989277
import re

import test_author


VALID_TEST = "def test_placeholder():\n    assert 1 + 1 == 2\n"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def plant_probe_standin(repo_root, log_path):
    base = repo_root / "gen" / "test-probe"
    base.mkdir(parents=True, exist_ok=True)
    source = (
        "class _Report:\n"
        "    def __init__(self, ok, findings):\n"
        "        self.ok = ok\n"
        "        self.findings = findings\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    with open(" + repr(str(log_path)) + ", 'a', encoding='utf-8') as fh:\n"
        "        fh.write('probe ' + repr(module_name) + '\\n')\n"
        "    return _Report(True, [])\n"
    )
    (base / "test_probe.py").write_text(source, encoding="utf-8")


def make_mock(prompts):
    def backend(prompt, model, **params):
        prompts.append(prompt)
        nonce = re.findall(r"-----BEGIN FILE ([0-9a-f]{32})-----", prompt)[-1]
        text = (
            "-----BEGIN FILE " + nonce + "-----\n"
            + VALID_TEST
            + "\n-----END FILE " + nonce + "-----"
        )
        return {"text": text, "model": model, "backend": "mock", "model_call_error": None}

    return backend


def base_bundle():
    return {
        "component_id": "comp-widget-maker",
        "criterion_id": "AC-WIDGET-MAKER-001",
        "covers": "R-WIDGET-MAKER-001",
        "criterion_text": "Given a widget\nWhen it is made\nThen it exists",
        "requirement_text": "R-WIDGET-MAKER-001 - a widget MUST be made.",
        "interface": "make_widget() -> dict",
        "glossary": "",
        "dependency_interfaces": {},
    }


def test_prompt_holds_lint_self_check_block_with_module_substituted(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo1"
    repo_root.mkdir()
    monkeypatch.chdir(repo_root)
    log_path = tmp_path / "probe1.log"
    plant_probe_standin(repo_root, log_path)

    prompts = []
    bundle = base_bundle()
    result = test_author.author_test(
        bundle, "mock", repo_root=repo_root, llm_backend=make_mock(prompts)
    )

    assert field(result, "model_call_error") is None
    assert len(prompts) >= 1
    first = prompts[0]
    lines = first.splitlines()
    assert "    import widget_maker" in lines
    assert "    assert spec_linter.lint(None, repo_root).hard_failures == 0" in lines
    assert "@MODULE@" not in first


def test_prompt_block_uses_first_module_name(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo2"
    repo_root.mkdir()
    monkeypatch.chdir(repo_root)
    log_path = tmp_path / "probe2.log"
    plant_probe_standin(repo_root, log_path)

    prompts = []
    bundle = base_bundle()
    bundle["module_names"] = ["alpha_mod", "beta_mod"]
    result = test_author.author_test(
        bundle, "mock", repo_root=repo_root, llm_backend=make_mock(prompts)
    )

    assert field(result, "model_call_error") is None
    assert len(prompts) >= 1
    first = prompts[0]
    lines = first.splitlines()
    assert "    import alpha_mod" in lines
    assert "    import widget_maker" not in lines