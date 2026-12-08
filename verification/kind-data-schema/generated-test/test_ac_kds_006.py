# hotdocs-criterion: sha256:af9021d2abe2f7942f8fdda8124e98ca9cf560ee4168ef71b1aeddeed23d97d6
import kind_data_schema


EXPECTED = {"ok": True, "reason": "", "versions": {}, "lockfile_sha256": None}


def test_ac_kds_006_provision_twice_returns_fresh_constant_dicts(tmp_path):
    repo_root = tmp_path

    first = kind_data_schema.provision(repo_root)
    second = kind_data_schema.provision(repo_root)

    assert isinstance(first, dict)
    assert isinstance(second, dict)
    assert first == EXPECTED
    assert second == EXPECTED
    assert first is not second

    assert list(tmp_path.iterdir()) == []