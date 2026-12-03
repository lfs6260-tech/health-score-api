# Health Score API

The back end for my [customer health score calculator](https://lfs6260-tech.github.io/lela-portfolio/projects/health-score.html). It stores customer accounts in a database, scores how healthy each one is, and tells a customer success team which accounts need attention first and what to do about them.

> **Tendwell Health** is a made-up digital health company, and every account here is sample data.

## Why it exists

The calculator on my portfolio runs entirely in the browser with sample data. A real customer success team would need more: one shared place to store accounts, scores that update as data changes, and a way for other tools to ask "who's at risk?" This API is that layer. It uses the **same scoring model** as the calculator, and the tests check that both give the same score for every sample account.

## What it does

| Endpoint | What it's for |
|---|---|
| `GET /accounts` | Every account with its score, most at risk first. Filter with `?tier=At risk` or `?urgent=true`. |
| `GET /accounts/summary` | The whole book of business: average score, accounts per status, and urgent renewals. |
| `GET /accounts/{id}` | One account with its score, signal breakdown and next steps. |
| `POST /accounts` | Add an account. |
| `PUT /accounts/{id}` | Update an account, for example after a check-in call. |
| `DELETE /accounts/{id}` | Remove an account. |
| `POST /score` | Score an account without saving it, for what-if checks. |
| `GET /accounts/export.csv` | Download all accounts as a CSV the calculator can load. |
| `POST /accounts/import` | Add accounts from a CSV (send it with `Content-Type: text/csv`). Add `?replace=true` to start fresh. |
| `GET /model` | The signals, weights and thresholds behind the score. |

Every account is checked before it's saved. For example, activation must be 0–100%, and critical tickets can't outnumber open tickets.

## How the score works

Seven signals each get a score from 0 to 100, then they're combined by weight:

| Signal | Weight |
|---|---|
| Patient activation | 25% |
| Usage trend | 15% |
| Support issues | 15% |
| Satisfaction (NPS) | 15% |
| Staff engagement | 10% |
| Executive sponsor | 10% |
| Onboarding | 10% |

**Healthy** is 75 or above, **Watch** is 55–74, and **At risk** is below 55. Every signal under 60 gets a recommended next step, starting with the one that costs the most points. A struggling account that renews within 90 days is flagged as urgent. The full model is in [`app/scoring.py`](app/scoring.py).

## Run it on your computer

You need Python 3.10 or newer.

```bash
python3 -m venv .venv
source .venv/bin/activate        # On Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Then open **http://127.0.0.1:8000/docs**. FastAPI builds an interactive page where you can try every endpoint. On first start, the database is filled with the sample accounts from [`data/accounts.csv`](data/accounts.csv).

To see the API's data in the calculator, open the calculator with the API's address added, for example:
`https://lfs6260-tech.github.io/lela-portfolio/projects/health-score.html?api=https://YOUR-API-ADDRESS`

To run the tests:

```bash
pytest
```

## Put it online

[`render.yaml`](render.yaml) has the settings to host it on [Render](https://render.com)'s free plan: create a Render account, choose **New → Blueprint**, and pick this repo. On the free plan the database resets whenever the service restarts, which is fine for a demo. A real deployment would use a hosted database such as Postgres.

## What's inside

```
app/
  main.py      The API endpoints
  scoring.py   The health score model (signals, weights, next steps)
  models.py    What an account looks like, and the rules for valid data
  db.py        Saving accounts in SQLite, plus CSV import and export
data/
  accounts.csv Sample accounts used to fill the database
tests/         Checks for the scoring model and every endpoint
```

## What a production version would add

- Pulling usage data automatically from the product instead of entering it by hand
- Logins, so each customer success manager sees their own accounts
- Alerts, such as an email when an account drops to "At risk"
- Score history, to show whether an account is getting healthier over time

Built by [Lela Schneiderman](https://lfs6260-tech.github.io/lela-portfolio) with Python, FastAPI and SQLite.
