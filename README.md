# GoBus — Multi-Operator Bus Booking Platform

GoBus connects passengers with multiple bus operators through a shared trip search and booking experience.

## Stack

- Frontend: React, Vite, JavaScript
- Backend: Python, FastAPI, SQLAlchemy, Pydantic
- Database: MySQL with Alembic migrations

## Local setup

### 1. Backend environment

From the repository root, create and activate a virtual environment, then install the backend requirements:

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Edit `backend/.env` with the local MySQL connection details and a long random `JWT_SECRET_KEY`. Keep `.env` private. Create the configured MySQL database/user before starting the API.

Run database migrations. They add role permissions, backfill memberships for existing operator owners and active administrator accounts, add guest checkout, and restrict document uploads to operator owners:

```bash
alembic upgrade head
```

Create the first administrator interactively; the script prompts for credentials and does not put a default password in source code:

```bash
python scripts/create_admin.py
```

Start the backend:

```bash
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

API docs: <http://127.0.0.1:8000/docs>
Health: <http://127.0.0.1:8000/health>

### 2. Frontend

In a second terminal:

```bash
cd frontend
npm install
cp .env.example .env.local
npm run dev -- --host 127.0.0.1
```

The local API URL is configured with `VITE_API_BASE_URL` in `frontend/.env.local`. The default is `http://127.0.0.1:8000/api/v1`.

### 3. Local comparison trips

The local database may have no upcoming schedules. Add a safe, repeatable set of demo trips for all approved operators and active buses on the shared Mumbai–Lonavala–Pune corridor:

```bash
cd backend
PYTHONPATH=. .venv/bin/python scripts/seed_local_demo.py --dry-run
PYTHONPATH=. .venv/bin/python scripts/seed_local_demo.py --apply
```

The seeder adds the next 14 days of trips and gives each operator a slightly different Mumbai–Pune fare. It does not delete existing records. The search form opens with Mumbai, Pune, and tomorrow selected as a ready-to-try example.

## Account types

- **Passenger:** Register or book as a guest. Search supports passenger counts and intermediate stops; customers can view history, download tickets, cancel eligible bookings, and see simulated refund status.
- **Operator:** Apply through the account dialog. An administrator must approve the company before operator login is enabled. Operators can manage buses/seats, routes/stops/fares, trips, staff access, amenities, cancellation rules, schedule settings, and company documents; bookings are scoped to their operator.
- **Administrator:** Create the first account with `python scripts/create_admin.py`, then sign in through the Admin tab. Administrator actions are checked by backend permissions and include company/user review, platform data, refunds, and document review.

## Checks

From `frontend/`:

```bash
npm run lint
npm run test
npm run build
```

From `backend/`:

```bash
.venv/bin/python -m compileall -q app migrations/versions scripts tests
.venv/bin/python -m unittest discover -s tests -v
```

The backend workflow tests use a fresh in-memory SQLite database and do not touch the configured MySQL database. Frontend tests use Vitest and jsdom, covering trip-search submission and operator login routing.

## Demo payment and refunds

Payments and refunds are simulated. No real payment details are collected and no real money is moved. The passenger flow offers successful and failed demo payment outcomes; failed payment releases seats.

## Deployment

Deployment files and the Vercel/AWS setup steps are in [`deployment/README.md`](deployment/README.md). Vercel hosts the Vite frontend; AWS ECS Express Mode hosts the FastAPI container and RDS provides MySQL. AWS account authentication and billable cloud resources are required before a public URL can be created. Never commit local `.env` files, database passwords, or JWT secrets.
