import pytest

from finder import find_locators, is_stable, open_page, scan
from repair import to_locator


def test_every_locator_finds_one_element(page, site):
    open_page(page, f"{site}/v1.html")
    elements = scan(page).elements
    assert len(elements) == 12
    for element in elements:
        assert to_locator(page, element.locator).count() == 1, element.locator


def test_labels_and_locators(page, site):
    open_page(page, f"{site}/v1.html")
    found = {element.label: element for element in scan(page).elements}
    assert found["Log in"].locator == 'get_by_role("button", name="Log in")'
    assert found["q"].role == "textbox"  # no label, so the name attribute is used
    assert "content_frame" in found["Start chat"].locator


def test_position_locators_are_marked_not_stable(page, site):
    open_page(page, f"{site}/v1.html")
    unstable = [element.label for element in scan(page).elements if not element.stable]
    assert unstable == ["Add", "Add"]


def test_linked_pages_stay_on_the_same_site(site):
    pages = find_locators(f"{site}/v1.html", pages=5)
    assert [page.url for page in pages] == [f"{site}/v1.html", f"{site}/v2.html"]


def test_local_files_are_refused(page):
    with pytest.raises(ValueError, match="http"):
        open_page(page, "file:///etc/passwd")


def test_a_counter_in_the_name_is_not_stable():
    assert not is_stable('get_by_role("link", name="English 7,275,000+ articles")')
    assert is_stable('get_by_role("button", name="Step 2")')
