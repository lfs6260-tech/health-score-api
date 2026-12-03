"""Request and response shapes. FastAPI uses these to validate input and document the API."""

from __future__ import annotations

from pydantic import BaseModel, Field, model_validator


class AccountIn(BaseModel):
    name: str = Field(..., min_length=1, max_length=120, examples=["Northgate Senior Living"])
    activation: int = Field(..., ge=0, le=100, description="% of enrolled patients who used the app in the last 30 days")
    trend: int = Field(..., ge=-50, le=50, description="% change in weekly active patients over the last 30 days")
    logins: int = Field(..., ge=0, le=10, description="Staff dashboard logins per week (10 means 10 or more)")
    tickets: int = Field(..., ge=0, le=8, description="Open support tickets")
    critical: int = Field(..., ge=0, le=4, description="Open tickets that block patient care")
    nps: int = Field(..., ge=-100, le=100, description="Net Promoter Score from the last survey")
    renewal: int = Field(..., ge=0, le=365, description="Days until the contract renews")
    sponsor: bool = Field(..., description="Is an executive sponsor engaged?")
    onboarded: bool = Field(..., description="Is onboarding complete?")

    @model_validator(mode="after")
    def critical_within_tickets(self) -> "AccountIn":
        if self.critical > self.tickets:
            raise ValueError("critical tickets can't be more than open tickets")
        return self


class Account(AccountIn):
    id: int


class SignalScore(BaseModel):
    key: str
    label: str
    weight: int
    score: int


class Step(BaseModel):
    title: str
    detail: str
    signal: str


class ScoreResult(BaseModel):
    score: int
    tier: str
    urgent: bool
    biggest_risk: str | None
    signals: list[SignalScore]
    next_steps: list[Step]


class ScoredAccount(Account):
    health: ScoreResult


class ImportResult(BaseModel):
    imported: int
    skipped: list[str]
