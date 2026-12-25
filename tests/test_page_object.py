from finder import Element, PageLocators, open_page, scan
from page_object import attribute_name, build_page_object, class_name


def test_names():
    used = set()
    assert attribute_name("button", "Add to cart", used) == "add_to_cart_button"
    assert attribute_name("button", "Add to cart", used) == "add_to_cart_button_2"
    assert attribute_name("button", "Login button", used) == "login_button"
    assert attribute_name("button", "סגירה", used) == "button"
    assert attribute_name("link", "3 items", used) == "link_3_items_link"


def test_class_name_comes_from_the_url_or_the_title():
    assert (
        class_name(PageLocators(url="https://a.com/login.html", title="A", elements=[]))
        == "LoginPage"
    )
    assert (
        class_name(PageLocators(url="https://a.com/", title="My Shop", elements=[])) == "MyShopPage"
    )
    assert class_name(PageLocators(url="https://a.com/", title="חנות", elements=[])) == "MainPage"


def test_text_from_the_page_cannot_add_code():
    element = Element(role="button", label='x"\nimport os', locator="locator('a')", stable=True)
    page = PageLocators(url='https://a.com/"\nimport os', title="", elements=[element])
    assert "\nimport os" not in build_page_object(page)


def test_generated_class_works(page, site):
    open_page(page, f"{site}/v1.html")
    code = {}
    exec(build_page_object(scan(page)), code)
    shop = code["V1Page"](page)
    shop.open()
    shop.email_address_input.fill("dana@example.com")
    assert shop.email_address_input.input_value() == "dana@example.com"
