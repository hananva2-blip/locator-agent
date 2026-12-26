import pytest
from PIL import Image

from finder import cut_out, find_locators, is_stable, open_page, scan
from locator_code import to_locator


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


def test_each_visible_element_gets_a_picture(page, site, tmp_path):
    open_page(page, f"{site}/v1.html")
    elements = scan(page, tmp_path).elements
    numbers = {int(file.stem) for file in tmp_path.glob("*.png")}
    assert numbers == set(range(1, len(elements) + 1))


def test_the_element_is_inside_a_red_frame():
    page = Image.new("RGB", (1000, 800), "white")
    box = {"x": 500, "y": 1300, "width": 100, "height": 40}
    image = cut_out(page, box, top=1000)
    assert image.size == (400, 180)
    assert image.getpixel((147, 90)) == (255, 0, 0)  # the left side of the frame
    assert image.getpixel((200, 90)) == (255, 255, 255)
    assert cut_out(page, box | {"x": -300}, top=1000) is None


def test_local_files_are_refused(page):
    with pytest.raises(ValueError, match="http"):
        open_page(page, "file:///etc/passwd")


def test_a_counter_in_the_name_is_not_stable():
    assert not is_stable('get_by_role("link", name="English 7,275,000+ articles")')
    assert is_stable('get_by_role("button", name="Step 2")')


def test_text_that_changes_on_every_load_is_not_stable(site):
    [result] = find_locators(f"{site}/rotating.html")
    advert, question, fixed = result.elements
    assert not advert.stable
    assert question.stable and question.locator == 'locator("#question")'
    assert fixed.stable and fixed.locator.startswith("get_by_role")


def test_a_headline_is_not_stable():
    assert not is_stable(f'get_by_role("link", name="{"news " * 20}")')


def test_other_locators_find_the_same_element(page):
    page.set_content("""
        <button id="save" data-test="save" title="Save it">Save</button>
        <button title="Save it">Cancel</button>
        <ul><li><button id="first">Add</button></li><li><button>Add</button></li></ul>
    """)
    save, _, add, _ = scan(page).elements
    assert save.locator == 'locator("[data-test=\\"save\\"]")'
    assert save.others == [
        'get_by_role("button", name="Save")',
        'locator("#save")',
        'get_by_text("Save", exact=True)',
    ]  # not the title: two buttons have it
    assert add.locator == 'locator("#first")' and add.stable
    for code in save.others:
        assert to_locator(page, code).get_attribute("id") == "save"
