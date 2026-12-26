"""Opens a page and finds a stable locator for every element a test would use."""

import os
import re
from collections import Counter
from contextlib import contextmanager
from io import BytesIO
from pathlib import Path
from urllib.parse import urldefrag, urljoin, urlparse

from PIL import Image, ImageDraw
from playwright.sync_api import Error, Page, sync_playwright
from pydantic import BaseModel

from alternatives import find_alternatives
from locator_code import to_locator

# The roles a test clicks, fills or reads
ROLES = {
    "button", "checkbox", "combobox", "heading", "link", "listbox", "menuitem",
    "option", "radio", "searchbox", "slider", "spinbutton", "switch", "tab", "textbox",
}  # fmt: skip

# Used when the element has no accessible name
OTHER_NAME = """e => e.placeholder || e.title || e.getAttribute("name") || e.id
    || e.innerText || e.querySelector("img")?.alt || "" """

PART = 2000  # pixels: the height of one picture


class Element(BaseModel):
    role: str
    label: str
    locator: str
    stable: bool
    others: list[str] = []  # more locators for the same element, the most stable first


class PageLocators(BaseModel):
    url: str
    title: str
    total: int = 0  # how many there are, when a limit leaves some out
    elements: list[Element]


@contextmanager
def open_browser():
    """BROWSER_CHANNEL=chrome uses the Chrome that is already installed."""
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("BROWSER_CHANNEL"))
        try:
            yield browser.new_context().new_page()
        finally:
            browser.close()


def open_page(page: Page, url: str) -> None:
    if urlparse(url).scheme not in ("http", "https"):
        raise ValueError("The URL must start with http:// or https://")
    page.goto(url, wait_until="domcontentloaded")
    wait_until_ready(page)


def wait_until_ready(page: Page) -> None:
    """Some sites never stop loading, so after a few seconds use what is on the page."""
    try:
        page.wait_for_load_state("load", timeout=5000)
        page.wait_for_load_state("networkidle", timeout=3000)
    except Error:
        pass


def is_stable(locator: str) -> bool:
    """Positions, long numbers such as counters, and long texts such as headlines change easily."""
    position = any(part in locator for part in (".nth(", ".first", ".last", " > ", ":nth-"))
    return not position and not re.search(r"\d{3}", locator) and len(locator) < 100


def list_nodes(tree: list) -> list[dict]:
    """The nodes a test would use, in the order of the page."""
    nodes = []
    for node in tree:
        if isinstance(node, dict):
            if node["role"] in ROLES and "ref" in node:
                nodes.append(node)
            nodes += list_nodes(node.get("children", []))
    return nodes


def scan(page: Page, images: Path | None = None, limit: int | None = None) -> PageLocators:
    """List the elements of the page that is open now."""
    nodes = list_nodes(page.aria_snapshot_json(mode="ai"))
    names = Counter((node["role"], node.get("name")) for node in nodes)
    elements, targets = {}, []
    for node in nodes:
        if len(elements) == limit:
            break
        role, name = node["role"], node.get("name", "")
        target = page.get_by_ref(node["ref"])
        try:
            codes = find_alternatives(page, target, role, name)
            if not codes or names[role, name] > 1:  # slow, so only when it is needed
                best = target.normalize()
                if best.count() != 1:
                    continue
                codes = add_code(codes, str(best))
            codes.sort(key=is_stable, reverse=True)  # keeps the order inside each group
            if codes[0] in elements:
                continue
            label = name or target.evaluate(OTHER_NAME)
        except Error:
            continue  # the element disappeared while we were reading the page
        elements[codes[0]] = Element(
            role=role,
            label=" ".join(label.split())[:80],
            locator=codes[0],
            stable=is_stable(codes[0]),
            others=codes[1:],
        )
        targets.append(target)
    if images:
        save_images(page, targets, images)
    return PageLocators(
        url=page.url, title=page.title(), total=len(nodes), elements=list(elements.values())
    )


def add_code(codes: list[str], code: str) -> list[str]:
    """Playwright's choice goes last, unless we already have it."""
    known = {other.replace(", exact=True", "") for other in codes}
    return codes if code.replace(", exact=True", "") in known else [*codes, code]


def works(page: Page, code: str) -> bool:
    locator = to_locator(page, code)
    try:
        return locator.count() == 1
    except Error:
        return False


def check_again(page: Page, elements: list[Element]) -> None:
    """The same page after another load. Ads and rotating content have new texts there."""
    for element in elements:
        codes = [code for code in (element.locator, *element.others) if works(page, code)]
        if codes:
            element.locator, *element.others = codes
            element.stable = is_stable(codes[0])
        else:
            element.stable = False


def save_images(page: Page, targets: list, folder: Path) -> None:
    """Cut the elements out of a few big pictures: much faster than a picture for each.

    The first element is 1.png. Elements that can't be seen have no picture.
    """
    folder.mkdir(parents=True, exist_ok=True)
    page.evaluate("scrollTo(0, 0)")
    width = page.viewport_size["width"]
    parts = {}  # the elements in each part of the page
    for number, target in enumerate(targets, start=1):
        try:
            box = target.bounding_box(timeout=1000)
        except Error:
            continue
        if box and box["y"] >= 0 and box["width"] >= 2 and box["height"] >= 2:
            parts.setdefault(int(box["y"] // PART), []).append((number, box))
    for part, boxes in parts.items():
        top = max(part * PART - 200, 0)
        area = {"x": 0, "y": top, "width": width, "height": PART + 700}
        try:
            picture = Image.open(BytesIO(page.screenshot(full_page=True, clip=area)))
        except Error:
            continue
        for number, box in boxes:
            if image := cut_out(picture, box, top):
                image.save(folder / f"{number}.png")


def cut_out(picture: Image.Image, box: dict, top: float) -> Image.Image | None:
    """The element in a red frame, with a bit of the page around it."""
    left, upper = box["x"], box["y"] - top
    right, lower = left + box["width"], upper + box["height"]
    if right <= 0 or left >= picture.width or upper >= picture.height:
        return None  # outside the page, for example a closed side menu
    side = max((400 - box["width"]) / 2, 30)
    above = max((180 - box["height"]) / 2, 30)
    area = (
        max(left - side, 0),
        max(upper - above, 0),
        min(right + side, picture.width),
        min(lower + above, picture.height),
    )
    image = picture.crop(area).convert("RGB")
    x, y = area[0], area[1]
    frame = (
        max(left - x - 4, 0),
        max(upper - y - 4, 0),
        min(right - x + 3, image.width - 1),
        min(lower - y + 3, image.height - 1),
    )
    ImageDraw.Draw(image).rectangle(frame, outline="red", width=3)
    return image


def links(page: Page) -> list[str]:
    """Links that stay on the same site."""
    found = page.locator("a[href]").evaluate_all("all => all.map(a => a.getAttribute('href'))")
    urls = [urldefrag(urljoin(page.url, href)).url for href in found]
    return [url for url in urls if urlparse(url)[:2] == urlparse(page.url)[:2]]


def find_locators(
    url: str, pages: int = 1, images: Path | None = None, limit: int | None = None
) -> list[PageLocators]:
    """Scan the URL, and then the pages it links to, up to the number of pages.

    With `images`, pictures of the elements are saved in a folder for each page: 1, 2, ...
    """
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
            again = page.context.new_page()  # loads while we scan the first tab
            again.goto(page.url, wait_until="commit")
            results.append(scan(page, images and images / str(len(results) + 1), limit))
            waiting += links(page)
            wait_until_ready(again)
            check_again(again, results[-1].elements)
            again.close()
    return results
