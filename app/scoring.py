"""Customer health score model.

This is the same model the front-end calculator uses, so a score from the API
always matches the score on the website. Each signal turns an account's inputs
into a 0-100 score, and the signals are combined using their weights.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Callable

HEALTHY_AT = 75   # total score at or above this is "Healthy"
WATCH_AT = 55     # total score at or above this (and below HEALTHY_AT) is "Watch"
WEAK_BELOW = 60   # a signal below this gets a recommended next step
URGENT_DAYS = 90  # a non-healthy account renewing within this many days is urgent


def clamp(value: float, low: float = 0, high: float = 100) -> float:
    return max(low, min(high, value))


def js_round(value: float) -> int:
    """Round half up, like JavaScript's Math.round, so results match the website exactly."""
    return math.floor(value + 0.5)


@dataclass(frozen=True)
class Signal:
    key: str
    label: str
    weight: int
    score: Callable[[dict], float]
    why: str
    action_title: str
    action_detail: str


SIGNALS: list[Signal] = [
    Signal("activation", "Patient activation", 25,
           lambda a: clamp(a["activation"]),
           "Patients only benefit if they actually use the app.",
           "Raise patient activation",
           "Run an enrollment push with the clinic: reminder messages, a simpler sign-up and talking points for staff."),
    Signal("trend", "Usage trend", 15,
           lambda a: clamp(60 + a["trend"] * 2),
           "A drop in usage is often the earliest warning sign.",
           "Find out why usage is dropping",
           "Check where patients are dropping off in the app, then schedule a call with the clinic to learn what changed."),
    Signal("logins", "Staff engagement", 10,
           lambda a: clamp(a["logins"] * 20),
           "If the care team isn't using it, patients won't either.",
           "Re-engage the care team",
           "Re-train the clinic's champions, share a one-page quick-start guide, and name a new champion if staff have turned over."),
    Signal("support", "Support issues", 15,
           lambda a: clamp(100 - a["tickets"] * 12 - a["critical"] * 25),
           "Unresolved problems, especially ones that block care, erode trust fast.",
           "Resolve open support issues",
           "Escalate critical tickets, agree on a fix timeline, and send the customer a weekly update until everything is closed."),
    Signal("nps", "Satisfaction", 15,
           lambda a: clamp((a["nps"] + 100) / 2),
           "How the customer feels predicts whether they'll renew.",
           "Follow up on low satisfaction",
           "Call the people who gave low scores, ask what isn't working, and tell them what you'll change."),
    Signal("sponsor", "Executive sponsor", 10,
           lambda a: 100 if a["sponsor"] else 25,
           "A leader who champions the product protects it at renewal time.",
           "Re-engage the executive sponsor",
           "Book a business review with the account's leadership to show patient outcomes and agree on goals."),
    Signal("onboarded", "Onboarding", 10,
           lambda a: 100 if a["onboarded"] else 30,
           "Accounts that never finish setup rarely reach full value.",
           "Finish onboarding",
           "Schedule the remaining setup sessions and confirm the integration with the clinic's systems is live."),
]

assert sum(s.weight for s in SIGNALS) == 100, "Signal weights must add up to 100"

RENEWAL_STEP = {
    "title": "Start the renewal plan",
    "detail": "Hold a business review that shows patient outcomes and a clear plan for fixing the issues below, before renewal talks begin.",
}


def tier_for(total: int) -> str:
    if total >= HEALTHY_AT:
        return "Healthy"
    if total >= WATCH_AT:
        return "Watch"
    return "At risk"


def evaluate(account: dict) -> dict:
    """Score one account. `account` needs the input fields defined in models.AccountIn."""
    parts = [
        {"key": s.key, "label": s.label, "weight": s.weight, "score": js_round(s.score(account))}
        for s in SIGNALS
    ]
    total = js_round(sum(p["score"] * p["weight"] for p in parts) / 100)
    tier = tier_for(total)

    by_key = {s.key: s for s in SIGNALS}
    # Weak signals, ranked by how many points each one costs the total (gap x weight), biggest first.
    weak = sorted(
        (p for p in parts if p["score"] < WEAK_BELOW),
        key=lambda p: (100 - p["score"]) * p["weight"],
        reverse=True,
    )
    urgent = tier != "Healthy" and account["renewal"] <= URGENT_DAYS

    steps = [{"title": by_key[p["key"]].action_title, "detail": by_key[p["key"]].action_detail, "signal": p["key"]} for p in weak]
    if urgent:
        steps.insert(0, {**RENEWAL_STEP, "signal": "renewal"})

    return {
        "score": total,
        "tier": tier,
        "urgent": urgent,
        "biggest_risk": weak[0]["label"] if weak else None,
        "signals": parts,
        "next_steps": steps,
    }


def describe_model() -> dict:
    return {
        "thresholds": {"healthy_at": HEALTHY_AT, "watch_at": WATCH_AT, "weak_signal_below": WEAK_BELOW, "urgent_within_days": URGENT_DAYS},
        "signals": [{"key": s.key, "label": s.label, "weight": s.weight, "why": s.why} for s in SIGNALS],
    }
