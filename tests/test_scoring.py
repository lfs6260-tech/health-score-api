from app.scoring import SIGNALS, evaluate

BASE = dict(activation=82, trend=6, logins=6, tickets=0, critical=0, nps=50, renewal=210, sponsor=True, onboarded=True)

# Scores the portfolio calculator shows for the sample accounts. The API must match them exactly.
EXPECTED = {
    "Riverside Family Clinic": (dict(BASE), 88, "Healthy"),
    "Northgate Senior Living": (dict(activation=41, trend=-18, logins=1, tickets=3, critical=1, nps=-10, renewal=60, sponsor=False, onboarded=True), 41, "At risk"),
    "Harbor Health Partners": (dict(activation=63, trend=-4, logins=3, tickets=2, critical=0, nps=20, renewal=120, sponsor=True, onboarded=True), 70, "Watch"),
    "Lakeview Cardiology": (dict(activation=55, trend=12, logins=4, tickets=1, critical=0, nps=35, renewal=300, sponsor=False, onboarded=False), 63, "Watch"),
    "Summit Employer Benefits": (dict(activation=30, trend=-25, logins=0, tickets=4, critical=2, nps=-35, renewal=45, sponsor=False, onboarded=False), 20, "At risk"),
    "Oakwood Community Health": (dict(activation=74, trend=2, logins=5, tickets=1, critical=0, nps=40, renewal=90, sponsor=True, onboarded=True), 82, "Healthy"),
}


def test_weights_add_to_100():
    assert sum(s.weight for s in SIGNALS) == 100


def test_matches_portfolio_calculator():
    for name, (inputs, score, tier) in EXPECTED.items():
        result = evaluate(inputs)
        assert (result["score"], result["tier"]) == (score, tier), name


def test_healthy_account_has_no_next_steps():
    result = evaluate(BASE)
    assert result["next_steps"] == []
    assert result["biggest_risk"] is None


def test_growing_usage_is_not_flagged():
    result = evaluate({**BASE, "trend": 1})
    assert "trend" not in [s["signal"] for s in result["next_steps"]]


def test_urgent_renewal_comes_first():
    inputs = EXPECTED["Northgate Senior Living"][0]
    result = evaluate(inputs)
    assert result["urgent"] is True
    assert result["next_steps"][0]["signal"] == "renewal"
    # Patient activation costs the most points, so it's the biggest risk.
    assert result["biggest_risk"] == "Patient activation"


def test_far_renewal_is_not_urgent():
    inputs = {**EXPECTED["Northgate Senior Living"][0], "renewal": 200}
    assert evaluate(inputs)["urgent"] is False
