"""Finds more ways to locate the same element, from the most stable to the least."""

import json

from playwright.sync_api import Error, Locator

TEST_IDS = ("data-testid", "data-test-id", "data-test", "data-qa", "data-cy")
READ = """(e, testIds) => (window.qaTarget = e, {
    test_id: testIds.find(name => e.getAttribute(name)),
    test_value: testIds.map(name => e.getAttribute(name)).find(Boolean),
    label: e.labels?.[0]?.innerText.trim() || e.getAttribute("aria-label"),
    placeholder: e.getAttribute("placeholder"),
    alt: e.getAttribute("alt"),
    title: e.getAttribute("title"),
    id: /^[a-z][\\w-]*$/i.test(e.id) ? e.id : "",
    name: e.getAttribute("name"),
    text: e.innerText?.trim(),
})"""


def quote(text: str) -> str:
    return json.dumps(text, ensure_ascii=False)


def candidates(page, role: str, name: str, found: dict):
    """Yields the code and the locator. The order is the stability."""
    if found.get("test_id"):
        css = f"[{found['test_id']}={quote(found['test_value'])}]"
        yield f"locator({quote(css)})", page.locator(css)
    if name:
        code = f"get_by_role({quote(role)}, name={quote(name)}"
        yield f"{code})", page.get_by_role(role, name=name)  # survives small text changes
        yield f"{code}, exact=True)", page.get_by_role(role, name=name, exact=True)
    for kind, find in (
        ("label", page.get_by_label),
        ("placeholder", page.get_by_placeholder),
        ("alt", page.get_by_alt_text),
        ("title", page.get_by_title),
    ):
        if text := found.get(kind):
            yield f"{find.__name__}({quote(text)}, exact=True)", find(text, exact=True)
    for css in (
        found.get("id") and f"#{found['id']}",
        found.get("name") and f"[name={quote(found['name'])}]",
    ):
        if css:
            yield f"locator({quote(css)})", page.locator(css)
    text = found.get("text")
    if text and "\n" not in text:
        yield f"get_by_text({quote(text)}, exact=True)", page.get_by_text(text, exact=True)


def find_alternatives(page, target: Locator, role: str, name: str) -> list[str]:
    """Only locators that find this element and no other."""
    results = []
    for code, locator in candidates(page, role, name, target.evaluate(READ, list(TEST_IDS))):
        if code.replace(", exact=True", "") in results:
            continue
        try:
            if locator.evaluate_all("all => all.length === 1 && all[0] === window.qaTarget"):
                results.append(code)
        except Error:
            pass
    return results
