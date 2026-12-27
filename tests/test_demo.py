"""The demo page changed in known ways. data-answer says which element is the right one."""

from demo import run_demo
from finder import Element
from repair import Result, fix_files


def test_demo():
    results = {result.old.label: result for result in run_demo()}
    found = {label: (result.found_by or result.status) for label, result in results.items()}
    assert found == {
        "Demo shop": "works",
        "Email": "other locator",
        "Password": "works",
        "Log in": "other locator",  # and not "Sign up"
        "Search products": "other locator",
        "Cart": "other locator",
        "Contact support": "label",
        "Wrap as a gift": "not found",
    }
    assert results["Log in"].new.label == "Sign in"
    assert results["Log in"].new.locator == 'locator("#login")'


def test_new_locators_are_written_in_the_tests(tmp_path):
    def element(code):
        return Element(role="button", label="", locator=code, stable=True)

    pairs = [("a()", "b()"), ("b()", "c()")]  # the first result must not change again
    results = [Result(old=element(a), new=element(b), status="repaired") for a, b in pairs]
    (tmp_path / ".venv").mkdir()
    (tmp_path / ".venv" / "x.py").write_text("a()")
    test = tmp_path / "test_shop.py"
    test.write_text("page.a()\npage.b()\npage.other()\n")
    assert fix_files(results, tmp_path) == {test: 2}
    assert test.read_text() == "page.b()\npage.c()\npage.other()\n"
    assert (tmp_path / ".venv" / "x.py").read_text() == "a()"
