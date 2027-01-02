# CaseCracker

Gamified business case learning platform where students analyse data, simulate decisions and earn scores, XP and badges. Built with React, FastAPI and PostgreSQL.

All companies, people and figures are fictional.

## Status

| Phase | Scope | State |
| --- | --- | --- |
| 1 | Accounts and roles, case library, and one full case (Café Crisis): evidence, Data Lab, questions, simulator, recommendation, score | Done |
| First review | Marketing Mystery as the second case, and the game layer: client messages, next-step guide, partner review, XP, levels and badges | Done |
| 2 | The other eight cases, dashboard, leaderboard, analytics | Next |
| 3 | Administrator screens, non-functional checks, deployment | Later |

## Run it on your computer

You need Python 3.13, Node.js 22 and Docker (or your own PostgreSQL 16).

**1. Database**, from the project folder:

```sh
docker compose up -d
```

**2. API**, in the `backend` folder:

```sh
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env             # Windows: copy .env.example .env, then set ADMIN_PASSWORD in it
alembic upgrade head             # create the tables
python -m app.seed               # load the cases and the first administrator
uvicorn app.main:app --reload
```

**3. Website**, in the `frontend` folder, in a second terminal:

```sh
npm install
npm run dev
```

Open http://localhost:5173 and create a student account. The API documentation is at http://localhost:8000/api/docs.

## Tests

The tests use their own database, which they wipe on every run:

```sh
docker compose exec db createdb -U casecracker casecracker_test   # once
cd backend && pytest
```

`pytest` also fails if coverage drops below 70%. GitHub Actions runs the tests, the lint check and the website build on every pull request.

## Update a copy you already have

Pull the new code, then run these in `backend` with the virtual environment active. Accounts and results are kept.

```sh
alembic upgrade head
python -m app.seed
```

## Where things are

```
backend/app/
  models.py            tables (SRS 2.11)
  security.py          passwords, tokens, role checks
  routers/             the API endpoints
  services/
    datalab.py         filters, charts, summaries, KPIs, expected answers
    simulator.py       decision rules and constraints
    evaluation.py      the 100-mark rubric
    gamification.py    XP, levels and badges
    case_check.py      what a case needs before it can be published
  content/             the cases, one file each
frontend/src/
  pages/               sign-in, library, case workspace, result
  workspace/           the six steps of a case
```

To add a case, copy `backend/app/content/case01_cafe_crisis.py`, add its name to `content/__init__.py`, and run `pytest` and then `python -m app.seed`. The tests check that its answers can be worked out and that its decisions are balanced. The seed adds new cases only, so it does not change a case that is already in the database.

## Where the build differs from the SRS

- `users.is_active` is new, because FR-13.1 needs deactivation.
- `cases.version` is new, and the title is unique per version. Section 2.12 releases a changed case as a new record, which a unique title would block.
- `login_failures` is a new table. It holds the count behind the limit of 5 failed logins per 15 minutes, so that the limit works across several API instances.
- The **partner review** is new. Once every question is answered, a student can ask twice per attempt how many answers need another look. It never says which, and no answer key leaves the server.
- The **client's messages** are new (`cases.story`). The closing one depends on the simulated result and the root cause. It does not affect the score.
- After submission, students see which answers were wrong and how to work them out, but not the correct value. Otherwise a second attempt could simply copy the answers.
- The recommendation's "solution" is a lead strategy chosen from the simulated plan. It earns its marks if it acts on the case's root cause.
- Citing evidence that does not support the case costs half of what a key item earns.
