"""Health Score API.

Run it with:  uvicorn app.main:app --reload
Then open http://127.0.0.1:8000/docs to try every endpoint in your browser.
"""

from __future__ import annotations

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse
from pydantic import ValidationError

from . import db
from .models import Account, AccountIn, ImportResult, ScoredAccount, ScoreResult
from .scoring import describe_model, evaluate


@asynccontextmanager
async def lifespan(_: FastAPI):
    db.init_db()
    yield


app = FastAPI(
    title="Health Score API",
    description=(
        "Stores customer accounts for Tendwell Health (a made-up digital health company) and scores how healthy each "
        "account is, using the same model as the calculator on Lela Schneiderman's portfolio. All data is sample data."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

# Let the portfolio site (and a local copy of it) call this API from the browser.
allowed = os.environ.get(
    "ALLOWED_ORIGINS",
    "https://lfs6260-tech.github.io,http://localhost:8000,http://127.0.0.1:8000,http://localhost:5500",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in allowed.split(",") if o.strip()],
    allow_methods=["*"],
    allow_headers=["*"],
)


def _scored(account: dict) -> dict:
    return {**account, "health": evaluate(account)}


def _or_404(account: dict | None, account_id: int) -> dict:
    if account is None:
        raise HTTPException(status_code=404, detail=f"No account with id {account_id}")
    return account


@app.get("/", tags=["About"])
def home():
    return {
        "name": "Health Score API",
        "docs": "/docs",
        "accounts": len(db.list_accounts()),
        "note": "Tendwell Health is a made-up company. All accounts are sample data.",
    }


@app.get("/model", tags=["About"])
def model():
    """The signals, weights and thresholds used to score accounts."""
    return describe_model()


@app.get("/accounts", response_model=list[ScoredAccount], tags=["Accounts"])
def list_accounts(
    tier: str | None = Query(None, description="Only show this status: Healthy, Watch or At risk"),
    urgent: bool | None = Query(None, description="Only show accounts that are (or aren't) urgent"),
):
    """All accounts with their health scores, most at risk first."""
    accounts = [_scored(a) for a in db.list_accounts()]
    if tier:
        accounts = [a for a in accounts if a["health"]["tier"].lower() == tier.lower()]
    if urgent is not None:
        accounts = [a for a in accounts if a["health"]["urgent"] == urgent]
    return sorted(accounts, key=lambda a: a["health"]["score"])


@app.get("/accounts/summary", tags=["Accounts"])
def summary():
    """Totals for the whole book of business: how many accounts in each status, and which need attention first."""
    accounts = [_scored(a) for a in db.list_accounts()]
    counts = {"Healthy": 0, "Watch": 0, "At risk": 0}
    for a in accounts:
        counts[a["health"]["tier"]] += 1
    urgent = sorted((a for a in accounts if a["health"]["urgent"]), key=lambda a: a["renewal"])
    return {
        "total_accounts": len(accounts),
        "average_score": round(sum(a["health"]["score"] for a in accounts) / len(accounts), 1) if accounts else None,
        "by_status": counts,
        "urgent_renewals": [
            {"id": a["id"], "name": a["name"], "renewal": a["renewal"], "score": a["health"]["score"]} for a in urgent
        ],
    }


@app.get("/accounts/export.csv", response_class=PlainTextResponse, tags=["Import and export"])
def export_csv():
    """Download every account as a CSV in the same format the calculator uploads."""
    return PlainTextResponse(
        db.to_csv(db.list_accounts()),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="accounts.csv"'},
    )


@app.post("/accounts/import", response_model=ImportResult, tags=["Import and export"])
async def import_csv(
    request: Request,
    replace: bool = Query(False, description="Delete existing accounts before importing"),
):
    """Add accounts from a CSV. Send the file as the request body with Content-Type: text/csv."""
    text = (await request.body()).decode("utf-8", errors="replace")
    try:
        rows, problems = db.parse_csv(text)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    valid = []
    for i, row in enumerate(rows):
        try:
            valid.append(AccountIn(**row).model_dump())
        except ValidationError as exc:
            problems.append(f"{row.get('name') or f'Row {i + 2}'}: {exc.errors()[0]['msg']}")

    if replace:
        db.delete_all()
    for row in valid:
        db.insert(row)
    return {"imported": len(valid), "skipped": problems}


@app.get("/accounts/{account_id}", response_model=ScoredAccount, tags=["Accounts"])
def get_account(account_id: int):
    return _scored(_or_404(db.get(account_id), account_id))


@app.post("/accounts", response_model=ScoredAccount, status_code=201, tags=["Accounts"])
def create_account(account: AccountIn):
    return _scored(db.insert(account.model_dump()))


@app.put("/accounts/{account_id}", response_model=ScoredAccount, tags=["Accounts"])
def update_account(account_id: int, account: AccountIn):
    return _scored(_or_404(db.update(account_id, account.model_dump()), account_id))


@app.delete("/accounts/{account_id}", status_code=204, tags=["Accounts"])
def delete_account(account_id: int):
    if not db.delete(account_id):
        raise HTTPException(status_code=404, detail=f"No account with id {account_id}")


@app.post("/score", response_model=ScoreResult, tags=["Scoring"])
def score(account: AccountIn):
    """Score an account without saving it, for what-if checks."""
    return evaluate(account.model_dump())
