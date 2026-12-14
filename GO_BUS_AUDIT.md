# GoBus Project Audit

**Audit date:** 12 December 2026  
**Repository:** `bus-booking-platform`  
**Scope:** Existing React/Vite frontend, FastAPI/SQLAlchemy backend, API routers, model/migration layout, local configuration, and deployment files.

## Executive summary

GoBus has a substantial data model and several working building blocks: role-specific login endpoints, operator-scoped permissions, operator approval APIs, route/bus APIs, a customer seat-lock and booking workflow, mock payments, PDF ticket generation, and cancellation/refund services. The current frontend exposes only the passenger search and booking flow. It does not expose passenger/operator/admin account selection, operator registration, workspaces, or booking history.

The repository is not yet a complete end-to-end multi-operator platform. There are material integration gaps: operator-created buses have no API-backed seat-layout setup; there is no trip scheduling/publishing API; route-stop/fare configuration is not exposed by the frontend; the admin APIs cover approvals and stop review but not the broader admin console; and local/deployment prerequisites are not fully declared. Customer search, payment, ticket, and cancellation paths also need backend validation and integration checks before they can be called reliable.

## Existing implementation

### Frontend

- React 19 and Vite, with one large `App.jsx` implementing search, stop selection, seat selection, passenger capture, mock payment, and ticket download.
- Central Axios client at `frontend/src/services/api.js` adds the JWT and clears it on most 401 responses.
- Passenger booking pages exist, but the UI calls only the standard customer login and registration endpoints.
- No frontend pages are present for operator registration/login, admin login, operator management, admin review, or customer booking history.
- Several visible workflow concerns were identified: a debug alert on login, a date minimum based on locale formatting, and navigation that could return to an already-created booking step.

### Backend APIs

- Customer authentication: `POST /auth/register`, `POST /auth/login`, `GET /auth/me`.
- Operator authentication/registration: `POST /operators/register`, `POST /auth/operator/login`, `GET /auth/operator/me`, `GET /operators/dashboard`.
- Administrator authentication: `POST /auth/admin/login`; admin APIs support pending operator review, operator decisions, platform stop management, and operator stop-request review.
- Operator bus management: create/list/read/update/status APIs.
- Operator route management: create/list/update/status, route-stop, and route-fare APIs.
- Customer trip discovery/booking: trip search, trip stops/seats, seat locks, booking creation/details/ticket, mock payment, cancellation, and admin refund processing.
- Operator permissions are checked in backend dependencies, and booking endpoints are customer-scoped.

### Data and infrastructure

- SQLAlchemy models cover users, roles, operators, buses/seats, routes/stops/fares, trips/inventory, bookings, payments, refunds, and related records.
- Only one initial Alembic migration is present; no focused automated test suite was found in the repository inventory.
- Local configuration uses `backend/.env`; it is ignored by Git. The checked-in `.env.example` contains placeholders.
- The frontend API base URL can be configured with `VITE_API_BASE_URL`, but falls back to localhost.
- No deployment files were found under `deployment/` or `docs/`. Deployment is explicitly out of scope for this stabilization phase.

## Critical gaps and risks

### P0 — Booking and trip operations

1. **No operator trip create/list/update API.** The schema and models include trips, trip stops, and trip seat inventory, but the API router only exposes public search/seat/lock operations. An operator cannot create a trip through the application.
2. **New buses are not bookable from the operator API path.** `create_bus` creates a `DRAFT` bus record only. The seed script creates seat layouts for its demo buses, but there is no bus-seat management API or operator workflow that creates a layout/inventory for newly created buses.
3. **Routes cannot be completed from the current UI.** Backend route-stop and fare endpoints exist, and activation requires at least two route stops, but the current frontend only has route create/status controls. It does not let an operator add approved stops or configure the matrix fares needed to book segments.
4. **Search filters need strengthening.** `search_trips` checks date, trip status, route/bus status, stop order, and fare matrix, but does not filter out unapproved operators or trips whose departure has already passed. Search should use actual selected trip-stop endpoints and exclude non-bookable trips.
5. **Passenger history is missing.** Booking detail is scoped by customer and ticket download is scoped, but there is no endpoint to list the current customer’s bookings. Cancellation exists but should be checked against policy configuration and surfaced as simulated refund status.

### P1 — Roles and management

1. **Role entry points are missing in the frontend.** Operator/admin credentials are not usable through the existing login modal.
2. **Admin support is partial.** Backend endpoints review operators and stops; there is no complete admin API/UI for users, all operators, buses, routes, trips, bookings, payments, statistics, or platform settings.
3. **Operator support is partial.** Models mention documents, staff, settings, amenities, and cancellation policies, but the API router inventory contains no complete management endpoints for several of these. Staff and operator documents are not surfaced in the frontend.
4. **No role-aware landing/refresh behavior.** The current frontend session state does not reliably restore a role-specific workspace after reload.

### P1 — Correctness and security checks

1. **Booking locks are checked when booking is created, and fare is calculated by the backend.** This is a good foundation; verify concurrent lock behavior against the actual MySQL engine and ensure every availability query uses the same overlap rules.
2. **Mock payment is intentionally demo-only.** It supports `SUCCESS` and `FAILED`, and marks payment/booking records in one transaction. The frontend currently hardcodes success, so failure recovery is not exercised in the UI.
3. **Refund processing is simulated.** The API currently requires admin authentication and updates a refund/payment; the UI must label it as a simulation.
4. **CORS is a fixed local list plus one configured frontend origin.** Production origins need environment configuration and a deployed backend must not use a permissive wildcard with credentials.
5. **The access token is stored in `localStorage`.** This has XSS exposure; protect rendering, minimize token lifetime, and assess a secure-cookie approach before production use.
6. **Ticket generation dependency is missing from `backend/requirements.txt`.** `ticket_service.py` imports ReportLab, but the declared dependencies do not include `reportlab`; ticket download may fail in a clean environment.
7. **Database connection pool is configured for one connection with no overflow.** That is restrictive for concurrent API use and must be adjusted conservatively after local load/concurrency checks.

### P2 — Local development and maintainability

1. **Automated tests were not found.** There is no isolated test DB setup or current regression suite in the repository inventory.
2. **Demo seed requirements are implicit.** The seed script expects roles, permissions, and an owner role to exist; a complete local setup path needs to document/provision these safely.
3. **No deployment setup is present.** This phase should finish local stability first; Vercel/AWS deployment will need separate environment, CORS, database, and hosting configuration after local verification.
4. **The main frontend component is monolithic.** Booking, authentication, and management screens should be split into focused components as they are completed, while retaining the existing React/Vite/Axios architecture.

## Proposed implementation order

1. **Finish role-aware frontend entry and customer account flows.** Add passenger/operator/admin login selection, customer/operator registration, role-aware session restoration, customer booking history/details, and connect existing admin/operator APIs to visible workspaces.
2. **Complete the operator booking supply chain.** Add a backend-backed seat layout for new buses; add safe trip scheduling/listing/status APIs that create trip stops and trip-seat inventory from approved route/bus data; expose route stops and matrix fare management; add operator passenger-booking visibility with operator scoping.
3. **Harden customer discovery and booking.** Enforce approved/active operator, bus, route, trip, date/departure, and valid stop-pair filters; return seat counts and available journey stops; test segment overlap and same-segment passenger rules; expose payment success/failure and recovery in the frontend.
4. **Complete admin visibility for existing capabilities.** Add dashboard counts and workable review screens for pending applications, stop requests, and refunds; clearly mark unsupported admin modules rather than presenting inert controls. Add backend endpoints only where the database model and requirements support a safe implementation.
5. **Repair local setup/dependencies and correctness issues.** Declare runtime dependencies such as ReportLab, document role/permission/demo seed prerequisites, validate migrations without resetting data, and tune CORS/session settings for local use.
6. **Add and run targeted automated checks.** Cover role authorization, operator isolation, route/fare/trip creation, search filters, booking/seat locks, payment outcomes, cancellation, and ticket generation using an isolated test configuration. Run frontend lint/build and the backend checks available in the environment.
7. **Write a final report.** Record completed work, exact checks and outcomes, known limitations, and exact local startup commands. Cloud deployment remains deferred per the project brief.

## Working tree context

At audit time, the active task already had uncommitted frontend polish changes from the preceding request. The current continuation also adds the first role-aware portal shell and a customer booking-history endpoint. These changes are part of the same requested stabilization effort and will be reviewed and tested in subsequent phases.

## Stabilization status

The baseline findings above describe the repository before this stabilization work. The current implementation adds customer, operator, and administrator portals; guest booking; customer history/profile; ticketing and cancellation/refund visibility; operator supply management and staff roles; document review; and administrator oversight. The README and `GO_BUS_FINAL_REPORT.md` describe the workflows and local setup.

Verification on 14 December 2026: frontend Vitest (2 tests), lint, and production build passed; backend `unittest` (8 tests) passed; local health endpoints confirmed MySQL connectivity; and role, guest-checkout, and document-permission migrations were applied to the configured local database. Cloud deployment and production-scale concurrency testing were not performed. The final report records current limitations.
