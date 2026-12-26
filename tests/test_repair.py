from types import SimpleNamespace

import pytest

from finder import open_page, scan
from locator_code import to_locator
from repair import Choice, Choices, repair_page


def number(table, label):
    """The number of a label in the prompt. A number is used as it is."""
    if isinstance(label, int):
        return label
    return next(int(row.split(".")[0]) for row in table.splitlines() if repr(label) in row)


class FakeClient:
    """Answers instead of Claude, so the tests are free."""

    def __init__(self, *pairs, stop_reason="end_turn"):
        self.beta = SimpleNamespace(messages=self)
        self.pairs, self.stop_reason, self.prompt = pairs, stop_reason, None

    def parse(self, messages, **options):
        self.prompt = messages[0]["content"]
        old_table, new_table = self.prompt.split("\n\nNew:\n")
        choices = [
            Choice(old_number=number(old_table, old), new_number=number(new_table, new))
            for old, new in self.pairs
        ]
        return SimpleNamespace(stop_reason=self.stop_reason, parsed_output=Choices(choices=choices))


def saved_and_answers(page, site):
    """The old locators, and which element each one pointed to."""
    open_page(page, f"{site}/v1.html")
    saved = [e for e in scan(page).elements if e.label not in ("Add", "Start chat", "Other site")]
    answers = {e.locator: answer(page, e.locator) for e in saved}
    open_page(page, f"{site}/v2.html")
    return saved, answers


def answer(page, locator):
    return to_locator(page, locator).get_attribute("data-answer")


def test_repair_by_label(page, site):
    saved, answers = saved_and_answers(page, site)
    results = {result.old.label: result for result in repair_page(page, saved)}
    status = {label: result.status for label, result in results.items()}
    assert status == {
        "Welcome": "works",
        "Email address": "works",  # Playwright matches a part of the name
        "Password": "works",
        "Log in": "not found",
        "Help center": "repaired",
        "q": "works",
        "סגירה": "works",
        "Wrap as a gift": "not found",
    }
    for result in results.values():
        if result.new:
            assert answer(page, result.new.locator) == answers[result.old.locator]


def test_ai_finds_a_button_with_a_new_name(page, site):
    saved, _ = saved_and_answers(page, site)
    client = FakeClient(("Log in", "Sign in"))
    results = {result.old.label: result for result in repair_page(page, saved, client)}
    assert answer(page, results["Log in"].new.locator) == "login"
    assert results["Log in"].found_by == "ai"
    assert results["Wrap as a gift"].status == "not found"
    assert "button: 'Log in'" in client.prompt


def test_bad_ai_answers_are_ignored(page, site):
    saved, _ = saved_and_answers(page, site)
    client = FakeClient((99, 0), (0, 99), (1, -1))
    assert "ai" not in [result.found_by for result in repair_page(page, saved, client)]


def test_refusal_is_an_error(page, site):
    saved, _ = saved_and_answers(page, site)
    with pytest.raises(RuntimeError, match="refusal"):
        repair_page(page, saved, FakeClient(stop_reason="refusal"))


def test_only_locators_are_accepted(page):
    for code in (
        "evaluate('1')",
        "locator('a').click()",
        "context.close()",
        "locator(__import__('os').name)",
        "locator('a'); import os",
        "locator()",
    ):
        with pytest.raises(ValueError, match="Not a locator"):
            to_locator(page, code)
