"""Opens a page and finds a stable locator for every element a test would use."""

import os
import re
from contextlib import contextmanager
from urllib.parse import urldefrag, urljoin, urlparse

from playwright.sync_api import Error, Page, sync_playwright
from pydantic import BaseModel

# The roles a test clicks, fills or reads
ROLES = {
    "button", "checkbox", "combobox", "heading", "link", "listbox", "menuitem",
    "option", "radio", "searchbox", "slider", "spinbutton", "switch", "tab", "textbox",
}  # fmt: skip

# Used when the element has no accessible name
OTHER_NAME = """e => e.placeholder || e.title || e.getAttribute("name") || e.id
    || e.innerText || e.querySelector("img")?.alt || "" """


class Element(BaseModel):
    role: str
    label: str
    locator: str
    stable: bool


class PageLocators(BaseModel):
    url: str
    title: str
    elements: list[Element]


@contextmanager
def open_browser():
    """BROWSER_CHANNEL=chrome uses the Chrome that is already installed."""
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("BROWSER_CHANNEL"))
        try:
            yield browser.new_page()
        finally:
            browser.close()


def open_page(page: Page, url: str) -> None:
    if urlparse(url).scheme not in ("http", "https"):
        raise ValueError("The URL must start with http:// or https://")
    page.goto(url)
    try:
        page.wait_for_load_state("networkidle", timeout=5000)
    except Error:
        pass  # some sites never stop loading; use what is on the page


def is_stable(locator: str) -> bool:
    """A position in the page, or a long number such as a counter, changes easily."""
    position = any(part in locator for part in (".nth(", ".first", ".last", " > ", ":nth-"))
    return not position and not re.search(r"\d{3}", locator)


def scan(page: Page) -> PageLocators:
    """List the elements of the page that is open now."""
    elements = {}

    def visit(node):
        if isinstance(node, str):
            return
        if node["role"] in ROLES and "ref" in node:
            try:
                target = page.get_by_ref(node["ref"])
                found = target.normalize()
                if found.count() == 1:
                    label = node.get("name") or target.evaluate(OTHER_NAME)
                    code = str(found)
                    elements[code] = Element(
                        role=node["role"],
                        label=" ".join(label.split())[:80],
                        locator=code,
                        stable=is_stable(code),
                    )
            except Error:
                pass  # the element disappeared while we were reading the page
        for child in node.get("children", []):
            visit(child)

    for node in page.aria_snapshot_json(mode="ai"):
        visit(node)
    return PageLocators(url=page.url, title=page.title(), elements=list(elements.values()))


def links(page: Page) -> list[str]:
    """Links that stay on the same site."""
    found = page.locator("a[href]").evaluate_all("all => all.map(a => a.getAttribute('href'))")
    urls = [urldefrag(urljoin(page.url, href)).url for href in found]
    return [url for url in urls if urlparse(url)[:2] == urlparse(page.url)[:2]]


def find_locators(url: str, pages: int = 1) -> list[PageLocators]:
    """Scan the URL, and then the pages it links to, up to the number of pages."""
    results, waiting, seen = [], [url], set()
    with open_browser() as page:
        while waiting and len(results) < pages:
            current = waiting.pop(0)
            if current in seen:
                continue
            seen.add(current)
            try:
                open_page(page, current)
            except Error:
                if not results:
                    raise  # the URL the user asked for does not open
                continue
            seen.add(page.url)
            results.append(scan(page))
            waiting += links(page)
    return results
