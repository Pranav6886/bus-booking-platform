# GoBus Stabilization Report

**Date:** 14 December 2026
**Scope:** Local multi-role booking platform stabilization. Cloud hosting was not performed.

## Completed

- Reworked the public frontend and added passenger, operator, and administrator login/registration entry points with role-specific workspaces.
- Completed customer and guest booking paths, trip search by city or route stop, passenger-count availability, seat locking, demo payment outcomes, ticket download, cancellation, and refund visibility.
- Added customer booking history and profile management.
- Added operator workflows for buses and seating, routes, stops/fares, trip scheduling, scoped booking visibility, staff roles, amenities, schedule settings, cancellation policy, and company documents.
- Added administrator views and APIs for operators, users, platform data, stops, refunds, amenities, and company document review.
- Added role/permission and guest-checkout migrations, safer operator document permissions, an interactive first-admin creation script, and local setup documentation.
- Updated API pool/timezone/document storage configuration and declared the PDF ticket dependency.

## Verification

- Frontend `npm run test`: 2 tests passed.
- Frontend `npm run lint`: passed.
- Frontend `npm run build`: passed.
- Backend `.venv/bin/python -m unittest discover -s tests -v`: 8 tests passed.
- Backend `compileall`: passed in the previous verification run.
- Local API `/health` and `/health/database`: returned healthy and confirmed MySQL connectivity in the previous verification run.
- Alembic migrations were applied to the configured local MySQL database through the guest-checkout and operator-document-permission revisions. Offline SQL generation also passed.
- `git diff --check`: passed before the final documentation edits; rerun before commit.

## Limits

- Payments and refunds are simulated; no external payment gateway or money movement is configured.
- Workflow tests use SQLite. Parallel seat-lock contention and production-scale behavior have not been load-tested against MySQL.
- Browser end-to-end coverage is limited to the two focused Vitest UI tests; the full workflows still need manual acceptance checks.
- Vercel/AWS deployment, production secrets, CORS origins, HTTPS, domain setup, and production database provisioning are not configured. This is intentionally left for the deployment phase.

## Local startup

See `README.md` for setup. In brief: configure `backend/.env`, run `alembic upgrade head`, create the first admin with `python scripts/create_admin.py`, start FastAPI, then configure `frontend/.env.local` and start Vite.
