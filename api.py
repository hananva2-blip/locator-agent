"""The HTTP endpoints. Run: uvicorn api:app"""

from typing import Annotated

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse, PlainTextResponse
from playwright.sync_api import Error
from pydantic import HttpUrl

from finder import PageLocators, find_locators
from page_object import build_page_object
from repair import Result, repair

app = FastAPI(title="Locator agent")


@app.exception_handler(Error)
def page_did_not_open(request: Request, error: Error):
    return JSONResponse({"detail": error.message.splitlines()[0]}, status_code=502)


@app.get("/locators")
def get_locators(url: HttpUrl, pages: Annotated[int, Query(ge=1, le=10)] = 1) -> list[PageLocators]:
    return find_locators(str(url), pages)


@app.get("/page-object", response_class=PlainTextResponse)
def get_page_object(url: HttpUrl) -> str:
    return build_page_object(find_locators(str(url))[0])


@app.post("/repair")
def repair_locators(saved: PageLocators) -> list[Result]:
    try:
        return repair(saved)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
