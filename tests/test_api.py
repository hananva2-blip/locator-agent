import pytest
from fastapi.testclient import TestClient

from api import app


@pytest.fixture
def api():
    return TestClient(app)


def test_locators_and_repair(api, site):
    response = api.get("/locators", params={"url": f"{site}/v1.html"})
    assert response.status_code == 200
    saved = response.json()[0]
    assert len(saved["elements"]) == 12

    results = api.post("/repair", json=saved).json()
    assert {result["status"] for result in results} == {"works"}


def test_page_object(api, site):
    response = api.get("/page-object", params={"url": f"{site}/v1.html"})
    assert "class V1Page:" in response.text


@pytest.mark.parametrize("url", ["file:///etc/passwd", "not a url"])
def test_bad_url(api, url):
    assert api.get("/locators", params={"url": url}).status_code == 422


def test_site_that_does_not_open(api):
    response = api.get("/locators", params={"url": "http://127.0.0.1:1/"})
    assert response.status_code == 502


def test_repair_refuses_other_code(api, site):
    element = {"role": "button", "label": "x", "locator": "evaluate('1')", "stable": True}
    saved = {"url": f"{site}/v1.html", "title": "", "elements": [element]}
    assert api.post("/repair", json=saved).status_code == 422
