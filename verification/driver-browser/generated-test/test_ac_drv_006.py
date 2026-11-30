# hotdocs-criterion: sha256:3695f08e13f223227912e1522eeb94c5ce5ff17a45514d66a84328da90cccd7a
import re
from pathlib import Path

import pytest

import driver_browser


REPO_ROOT = Path.home() / ".cache" / "hotdocs-test"


@pytest.fixture(scope="session")
def provisioned():
    result = driver_browser.provision(REPO_ROOT)
    ok = result["ok"] if isinstance(result, dict) else getattr(result, "ok")
    if not ok:
        reason = result["reason"] if isinstance(result, dict) else getattr(result, "reason")
        pytest.fail("browser provisioning failed: " + str(reason))
    return result


PAGE = (
    "<!DOCTYPE html>\n"
    "<html>\n"
    "<head><meta charset=\"utf-8\"><title>AC-DRV-006</title></head>\n"
    "<body>\n"
    "<input id=\"n\" value=\"7\">\n"
    "<a id=\"l\" href=\"x.html\" data-k=\"v\">Link</a>\n"
    "<input id=\"c\" type=\"checkbox\" checked>\n"
    "<div id=\"box\" style=\"position:absolute;left:10px;top:20px;width:30px;height:40px\"></div>\n"
    "<ul><li>one</li><li>two</li><li>three</li></ul>\n"
    "</body>\n"
    "</html>\n"
)


def test_ac_drv_006_reads_values_attributes_box_nth_and_scoped_find(provisioned, tmp_path):
    page_path = tmp_path / "index.html"
    page_path.write_text(PAGE, encoding="utf-8")

    session = driver_browser.open_session(REPO_ROOT, tmp_path)
    try:
        page = session.open(page_path, width=400, height=300)

        assert page.find(css="#n").value() == "7"

        link = page.find(css="#l")
        assert link.attribute("data-k") == "v"
        assert link.attribute("missing") is None

        assert page.find(css="#c").checked() is True

        assert page.find(css="#box").box() == {"x": 10, "y": 20, "width": 30, "height": 40}

        assert page.find(css="li").nth(1).text() == "two"

        assert page.find(css="ul").find(text="three").text() == "three"

        with pytest.raises(Exception, match="^" + re.escape("3 elements match css=li") + "$") as excinfo:
            page.find(css="li").text()
        assert isinstance(excinfo.value, driver_browser.BrowserError)
        assert str(excinfo.value) == "3 elements match css=li"
    finally:
        session.close()