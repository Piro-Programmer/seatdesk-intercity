# SeatDesk-Intercity

A seat-booking desk for intercity bus travel, with a separate dashboard for passengers, operators and conductors. All data is fictional.

## Live URLs

- Website (Vercel): https://intercity-masai.vercel.app
- API (Render): https://seatdesk-intercity.onrender.com
- API docs: https://seatdesk-intercity.onrender.com/docs

The first request can take up to a minute while the API wakes up.

## Tech stack

- **Backend:** Python 3.13, FastAPI, SQLAlchemy, Pydantic
- **Database:** SQLite
- **Auth:** bcrypt password hashing, JWT, role checks
- **Frontend:** plain HTML, CSS and JavaScript

## Features

- **Passenger:** search trips, hold seats, pay, cancel with a refund, see all bookings
- **Operator:** revenue, bookings by status, today's departures, release stale holds
- **Conductor:** passenger list for a trip, one-tap boarding, complete the trip
- **Assistant:** free-text trip search and travel advisory search

## Demo accounts

The password for every account is `SeatDesk@2026`.

| Role | Email |
|---|---|
| Passenger | `diya@mail.test` |
| Operator | `ops.manager@seatdesk.test` |
| Conductor | `conductor.one@seatdesk.test` |

## Local setup

Start the API (Windows PowerShell):

```
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env
python load_seed.py
uvicorn main:app --port 8000
```

On macOS or Linux, activate with `source .venv/bin/activate` instead.

Start the website in a second terminal:

```
cd web
python -m http.server 5500
```

Open http://localhost:5500 (not `127.0.0.1`, which the API's CORS rule blocks).

## Environment variables

| Name | Purpose |
|---|---|
| `DATABASE_URL` | Database address; SQLite by default |
| `JWT_SECRET` | Signs access tokens; use a long random value when hosted |
| `JWT_EXPIRE_MINUTES` | How long a sign-in lasts |
| `LLM_MODE` | `mock` (default, works offline) or `gemini` (also run `pip install google-genai`) |
| `GEMINI_API_KEY` | Only needed for `gemini` |
| `EXTRA_CORS_ORIGIN` | Website address allowed to call the API when hosted |

## Deployment

- **Render:** build with `pip install -r requirements.txt`, start with `uvicorn main:app --host 0.0.0.0 --port $PORT`, and set `JWT_SECRET` and `EXTRA_CORS_ORIGIN=https://intercity-masai.vercel.app`.
- **Vercel:** root directory `web`, framework "Other", no build command.

## Checks

With the API running and freshly loaded data:

```
python scripts/run_reports.py
python scripts/walkthrough.py
python load_seed.py
python scripts/check_part_c.py
```

## Team

| Name | Contribution |
|---|---|
| _to be added_ | _to be added_ |

## Known limitations

- Payments are simulated.
- The desk clock is fixed at 1 December 2026, 09:00.
- Conductors are not assigned to trips, so they pick one from the list.
- New accounts can only be created through the API.
