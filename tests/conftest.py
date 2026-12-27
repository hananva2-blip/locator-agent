from pathlib import Path

import pytest

from demo import serve
from finder import open_browser


@pytest.fixture(scope="session")
def site():
    with serve(Path(__file__).parent / "site") as address:
        yield address


@pytest.fixture
def page():
    with open_browser() as page:
        yield page
