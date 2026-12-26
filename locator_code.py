"""Turns saved locator text back into a Playwright locator."""

import ast

from playwright.sync_api import Page

ALLOWED = {
    "get_by_role", "get_by_label", "get_by_text", "get_by_test_id", "get_by_placeholder",
    "get_by_alt_text", "get_by_title", "locator", "filter", "nth", "first", "last", "content_frame",
}  # fmt: skip


def to_locator(page: Page, code: str):
    """Turn saved text into a locator without eval, so a file can't run other code."""

    def read(node):
        if isinstance(node, ast.Name) and node.id == "page":
            return page
        if isinstance(node, ast.Attribute) and node.attr in ALLOWED:
            return getattr(read(node.value), node.attr)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            args = [ast.literal_eval(arg) for arg in node.args]
            named = {arg.arg: ast.literal_eval(arg.value) for arg in node.keywords}
            return read(node.func)(*args, **named)
        raise ValueError(f"Not a locator: {code}")

    try:
        return read(ast.parse(f"page.{code}", mode="eval").body)
    except (SyntaxError, TypeError, ValueError) as error:
        raise ValueError(f"Not a locator: {code}") from error
