# GoBus hosting setup

The frontend is a Vite static site for Vercel. The FastAPI backend runs as a Docker container on Amazon ECS Express Mode, with MySQL on Amazon RDS. App Runner is not the target for a new AWS account because AWS stopped accepting new App Runner customers on 30 April 2026 and recommends ECS Express Mode.

## Vercel frontend

1. Import `Pranav6886/bus-booking-platform` from GitHub in Vercel.
2. Set **Root Directory** to `frontend`.
3. The checked-in `frontend/vercel.json` configures Vite, `npm ci`, `npm run build`, and `dist` output.
4. Add `VITE_API_BASE_URL` for Production and Preview. Use `https://<AWS-API-HOST>/api/v1` after the backend is deployed.
5. Deploy. Copy the resulting production `https://*.vercel.app` URL into the backend's `FRONTEND_URL` setting, then redeploy the backend.

## AWS backend and database

1. Choose an AWS region and create an RDS for MySQL instance and database. Keep the database private. Set a strong database password and store it in AWS Secrets Manager.
2. Create an ECR repository and build/push the backend image from `backend/` using `backend/Dockerfile`.
3. Create an ECS Express Mode service using the ECR image. Set container port `8000` and health check path `/health`.
4. Configure ECS task networking so the service can reach the private RDS instance. Allow inbound MySQL (`3306`) from the ECS task security group only.
5. Set ECS environment variables: `APP_ENV=production`, `DEBUG=false`, `API_V1_PREFIX=/api/v1`, `FRONTEND_URL=<Vercel production URL>`, `APP_TIMEZONE=Asia/Kolkata`, `DB_HOST=<RDS endpoint>`, `DB_PORT=3306`, `DB_NAME=bus_booking_platform`, `DB_USER=<application DB user>`, and `JWT_SECRET_KEY=<long random secret>`. Keep passwords in Secrets Manager; never put them in Git or Vercel.
6. Apply schema updates against RDS before public use. Run `alembic upgrade head` from the backend image as a one-off ECS task using the same environment and secrets.
7. Check `https://<AWS-API-HOST>/health` and `/health/database`, then set `VITE_API_BASE_URL` in Vercel and redeploy the frontend.

## Before opening the site publicly

- Operator documents and generated tickets currently use local filesystem paths. Fargate task filesystems are ephemeral, so uploads/downloads need persistent AWS storage before relying on them in production.
- The demo payment workflow is simulated and must not be treated as real payment processing.
- Seed demo trips only after the cloud database is configured. The local demo database must not be copied to RDS without an explicit data migration and review.
- ECS Express Mode creates billable AWS resources, including Fargate capacity and load balancing; RDS is billed separately. Review the AWS estimate and expected running costs in the account before creating resources.
