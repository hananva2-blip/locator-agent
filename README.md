# locator-agent

Give it a URL. It opens the page in a real browser, finds a stable locator for every button, link and field, and writes a Playwright Page Object in Python. When the site changes later, it finds the locators that broke and suggests new ones.

```
$ python main.py find https://the-internet.herokuapp.com/login
https://the-internet.herokuapp.com/login: 9 locators, 9 stable -> pages/1_LoginPage.py
```

```python
class LoginPage:
    URL = "https://the-internet.herokuapp.com/login"

    def __init__(self, page: Page):
        self.page = page
        self.username_input = page.get_by_role("textbox", name="Username")
        self.password_input = page.get_by_role("textbox", name="Password")
```

## Run it

```bash
pip install -r requirements.txt
playwright install chromium        # or set BROWSER_CHANNEL=chrome to use your Chrome

python main.py find https://example.com --pages 5     # also scan linked pages
python main.py find https://example.com --images      # also save a picture of each element
python main.py find https://example.com --limit 150   # a big page: only the first 150 elements
python main.py repair pages/1_LoginPage.json          # check saved locators
python main.py repair pages/1_LoginPage.json --fix tests   # and write the new ones in your tests
python main.py repair                                 # a demo: a shop page that changed
```

## Endpoints

```bash
docker build -t locator-agent .
docker run -p 127.0.0.1:8000:8000 locator-agent
```

| Endpoint | Returns |
|---|---|
| `GET /locators?url=...&pages=1` | Every element: role, label, locator, and whether it is stable |
| `GET /page-object?url=...` | The Page Object as Python code |
| `POST /repair` | Takes saved locators, says which still work and suggests new ones |

Interactive docs are at `http://localhost:8000/docs`.

The service opens any address it is given, so run it on your own machine and not on a public server.

## How it works

1. **Find.** Playwright's accessibility snapshot lists the elements, and `normalize()` picks the best locator for each: test id first, then role and name, and CSS only when there is nothing better. Every locator is checked to match exactly one element.
2. **Grade.** Locators that depend on a position (`.nth(2)`), on a long number (`7,275,000 articles`) or on a long text such as a headline are marked as not stable. Then the page is loaded again, and a locator that no longer works, such as the text of an ad, is not stable either. This way you know where to ask for a `data-testid`.
3. **Compare.** The other ways to find the same element (label, placeholder, id, text) are listed from the most stable to the least. Each one is checked too.
4. **Repair.** Each saved locator runs on the live page. For a broken one, plain code first tries the other locators that were saved for the same element: "Log in" became "Sign in", but its id is the same. Then it looks for the same role with a similar label, and picks it only when one element is clearly the best match.
5. **Ask AI only when needed.** With `--ai`, Claude gets the ones that are left, such as "Log in" that became "Sign in". It can only choose from elements that are on the page, and "none" is a valid answer. This needs an `ANTHROPIC_API_KEY`.

## Limits

- It sees the page as it is after loading. Menus and dialogs that open on click are not included.
- Pages behind a login are not supported yet.
- "Works" means the locator still finds exactly one element. Review a repair before you use it.

## Tests

`pytest` runs against two small local pages, an "old" and a "new" version of the same site. A hidden `data-answer` attribute tells the tests whether each repaired locator points to the right element. The AI is replaced by a fake client, so the tests are free.
