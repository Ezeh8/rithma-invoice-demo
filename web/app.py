"""The web pages. Run it from the project root:
uv run uvicorn web.app:app --reload
"""

import os
from pathlib import Path

from fastapi import FastAPI, Request, Response
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from engine.wording import pounds
from sample import check_sample_data

from .presenting import find_bill, present_run

WEB_DIR = Path(__file__).parent

# Everything is served from this site, so visitors' browsers contact no one else.
SECURITY_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'none'; style-src 'self'; font-src 'self'; img-src 'self'; "
        "form-action 'self'; base-uri 'none'; frame-ancestors 'none'"
    ),
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
    "X-Robots-Tag": "noindex",
}

# The sample never changes, so check it once. A broken sample stops the start-up
# instead of failing in front of a visitor.
SAMPLE_RUN = present_run(check_sample_data())
# The start page shows this bill, because its bank details have changed.
EXAMPLE_BILL = find_bill(SAMPLE_RUN, "BP-4410")

templates = Jinja2Templates(directory=WEB_DIR / "templates")
templates.env.filters["pounds"] = pounds
templates.env.globals["talk_to_us_url"] = os.environ.get("TALK_TO_US_URL") or "#talk-to-us"

app = FastAPI(title="Invoice Exception Handler", docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory=WEB_DIR / "static"), name="static")


@app.middleware("http")
async def add_security_headers(request: Request, call_next) -> Response:
    response = await call_next(request)
    response.headers.update(SECURITY_HEADERS)
    return response


@app.get("/", response_class=HTMLResponse)
def start_page(request: Request):
    return templates.TemplateResponse(request, "start.html", {"example": EXAMPLE_BILL})


@app.post("/sample", response_class=HTMLResponse)
def sample_results(request: Request):
    """A POST, because email scanners open links but do not press buttons."""
    return templates.TemplateResponse(request, "results.html", {"run": SAMPLE_RUN})


@app.get("/sample", response_class=HTMLResponse)
def sample_opened_directly(request: Request):
    return start_page(request)
