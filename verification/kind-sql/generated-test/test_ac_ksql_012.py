# hotdocs-criterion: sha256:a806ca037d759b87e6996bad90d728febbe0cba8152f3c0636bcbae6b29dda7a
import pytest

import kind_sql


ORIGINAL = b"-- name: q\r\nSELECT x FROM t WHERE NOT x.a < 1;\r\n"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def as_dict(site):
    if isinstance(site, dict):
        return dict(site)
    return {
        "description": field(site, "description"),
        "offset": field(site, "offset"),
        "token": field(site, "token"),
        "swap": field(site, "swap"),
    }


def test_ac_ksql_012_apply_site_replaces_one_token_keeping_crlf(tmp_path):
    path = tmp_path / "a.sql"
    path.write_bytes(ORIGINAL)

    sites = kind_sql.strength_sites(path)
    descriptions = [field(s, "description") for s in sites]
    assert descriptions == ["2: NOT -> (removed)", "2: < -> >=", "2: 1 -> 2"]

    # Removal of NOT leaves the surrounding whitespace and CRLF intact.
    kind_sql.apply_site(path, sites[0])
    assert path.read_bytes() == b"-- name: q\r\nSELECT x FROM t WHERE  x.a < 1;\r\n"

    # Restore and apply the comparison swap.
    path.write_bytes(ORIGINAL)
    assert path.read_bytes() == ORIGINAL
    kind_sql.apply_site(path, sites[1])
    assert path.read_bytes() == b"-- name: q\r\nSELECT x FROM t WHERE NOT x.a >= 1;\r\n"

    # A site whose token does not match the text raises and leaves the file alone.
    path.write_bytes(ORIGINAL)
    bad_site = dict(as_dict(sites[2]), token="7")
    with pytest.raises(ValueError):
        kind_sql.apply_site(path, bad_site)
    assert path.read_bytes() == ORIGINAL