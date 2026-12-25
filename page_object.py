"""Turns the locators of a page into a Page Object class."""

import json
import re
from urllib.parse import urlparse

from finder import PageLocators

ENDINGS = {
    "textbox": "input", "searchbox": "input", "spinbutton": "input",
    "combobox": "select", "listbox": "select", "heading": "title",
}  # fmt: skip


def words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())[:4]


def attribute_name(role: str, label: str, used: set[str]) -> str:
    """'Add to cart' button -> add_to_cart_button"""
    ending = ENDINGS.get(role, role)
    parts = words(label)
    if not parts or parts[-1] != ending:
        parts.append(ending)
    name = "_".join(parts)
    if name[0].isdigit():
        name = f"{ending}_{name}"
    base, number = name, 2
    while name in used:
        name, number = f"{base}_{number}", number + 1
    used.add(name)
    return name


def class_name(page: PageLocators) -> str:
    """/login.html -> LoginPage. The home page is named by its title."""
    last_part = urlparse(page.url).path.rstrip("/").split("/")[-1].split(".")[0]
    parts = words(last_part) or words(page.title) or ["main"]
    name = "".join(word.title() for word in parts)
    return ("Site" if name[0].isdigit() else "") + name.removesuffix("Page") + "Page"


def build_page_object(page: PageLocators) -> str:
    used = {"page", "open"}
    lines = [
        "from playwright.sync_api import Page",
        "",
        "",
        f"class {class_name(page)}:",
        f"    URL = {json.dumps(page.url)}",
        "",
        "    def __init__(self, page: Page):",
        "        self.page = page",
    ]
    for element in page.elements:
        name = attribute_name(element.role, element.label, used)
        note = "" if element.stable else "  # not stable: ask for a data-testid"
        lines.append(f"        self.{name} = page.{element.locator}{note}")
    lines += ["", "    def open(self):", "        self.page.goto(self.URL)", ""]
    return "\n".join(lines)
