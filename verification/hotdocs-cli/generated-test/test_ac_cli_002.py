# hotdocs-criterion: sha256:91026a70b1f5fa2c2996684be4ffca1221f7845df8637885ac9f0c9f4bb90a63
import json
import os
from pathlib import Path

import hotdocs_cli


ENV_NAME = "VAR_HOTDOCS_CONFIG"


def write_fake_lint(project, record_env=False):
    project = Path(project)
    target_dir = project / "gen" / "spec-linter"
    target_dir.mkdir(parents=True, exist_ok=True)
    log_path = str(project / "calls.log")
    if record_env:
        body = (
            "    entry = {'argv': list(argv), 'env': os.environ.get(" + repr(ENV_NAME) + ")}\n"
        )
    else:
        body = "    entry = list(argv)\n"
    source = (
        "import json\n"
        "import os\n"
        "\n"
        "LOG_PATH = " + repr(log_path) + "\n"
        "\n"
        "\n"
        "def main(argv=None):\n"
        + body +
        "    with open(LOG_PATH, 'a', encoding='utf-8') as handle:\n"
        "        handle.write(json.dumps(entry) + '\\n')\n"
        "    return 7\n"
    )
    (target_dir / "spec_linter.py").write_text(source, encoding="utf-8")
    return project / "calls.log"


def read_calls(log_path):
    log_path = Path(log_path)
    if not log_path.is_file():
        return []
    return [
        json.loads(line)
        for line in log_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def test_repo_root_appended_when_absent(tmp_path, monkeypatch):
    project = tmp_path / "project"
    project.mkdir()
    log_path = write_fake_lint(project)
    monkeypatch.chdir(project)

    hotdocs_cli.run(["lint", "a.md"], cwd=str(project))

    calls = read_calls(log_path)
    expected_root = os.path.abspath(str(project))
    assert calls == [["a.md", "--repo-root=" + expected_root]]


def test_repo_root_given_forwards_tokens_unchanged(tmp_path, monkeypatch):
    project = tmp_path / "project"
    project.mkdir()
    log_path = write_fake_lint(project)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)

    first = ["--repo-root", str(project), "a.md"]
    second = ["--repo-root=" + str(project)]

    hotdocs_cli.run(["lint"] + first, cwd=str(elsewhere))
    hotdocs_cli.run(["lint"] + second, cwd=str(elsewhere))

    calls = read_calls(log_path)
    assert calls == [first, second]
    for call in calls:
        count = sum(
            1 for token in call
            if token == "--repo-root" or token.startswith("--repo-root=")
        )
        assert count == 1


def test_hotdocs_config_set_and_restored(tmp_path, monkeypatch):
    project = tmp_path / "project"
    project.mkdir()
    (project / "hotdocs.toml").write_text("", encoding="utf-8")
    log_path = write_fake_lint(project, record_env=True)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)

    monkeypatch.delenv(ENV_NAME, raising=False)

    hotdocs_cli.run(["lint", "--repo-root", str(project)], cwd=str(elsewhere))
    assert ENV_NAME not in os.environ

    monkeypatch.setenv(ENV_NAME, "/x")
    hotdocs_cli.run(["lint", "--repo-root", str(project)], cwd=str(elsewhere))
    assert os.environ.get(ENV_NAME) == "/x"

    calls = read_calls(log_path)
    assert len(calls) == 2
    expected_config = os.path.join(os.path.abspath(str(project)), "hotdocs.toml")
    assert calls[0]["env"] == expected_config
    assert calls[1]["env"] == "/x"