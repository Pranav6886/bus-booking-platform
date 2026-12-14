# GoBus deployment

## What is deployed where

- Vite frontend: Vercel, project root `frontend`.
- FastAPI, MySQL, and Caddy HTTPS proxy: one Ubuntu Lightsail VM in Mumbai (`ap-south-1`).
- The server plan is the Linux/Unix IPv4 bundle with 2 GB RAM, currently $12/month. Do not select a larger plan or add paid snapshots, disks, databases, load balancers, or DNS resources without reviewing their separate cost first. AWS shows this bundle with a monthly transfer allowance; the Mumbai allowance is reduced by half.
- MySQL is private to the Docker network. Only SSH, HTTP, and HTTPS should be open in the Lightsail firewall. The API uses a static IPv4-backed `sslip.io` hostname so Caddy can request and renew HTTPS without buying a domain.

The Lightsail instance is billed while it exists, including when stopped, up to the plan cap for a full month. Delete it if you want billing to stop. A static IPv4 is free while attached to an instance. Check AWS Billing after deployment; promotional credits reduce eligible charges but do not make the instance free indefinitely.

## Lightsail stack files

`lightsail/compose.yaml` runs the backend, MySQL, and Caddy. Database, uploads, and Caddy certificate state are stored in Docker volumes on the instance. These volumes survive container replacement, but they are not a backup. Do not copy a local database containing personal data to AWS without reviewing and approving that data transfer.

The API is not reachable over plain HTTP from the Vercel site. Caddy obtains a public certificate for the `sslip.io` hostname and proxies HTTPS requests to FastAPI.

## After the Lightsail instance exists

Use Ubuntu 24.04 LTS, the $12/month 2 GB IPv4 plan, and Mumbai. Attach a static IPv4. Set the instance firewall to allow TCP 22 from your current IP address and TCP 80/443 from anywhere; do not expose port 3306 or 8000. Do not enable automatic snapshots unless you have reviewed the additional charge.

The instance's cloud-init installs Docker Engine, Compose, Git, and a 1 GB swap file. Wait for the instance to finish its first boot, then connect (Lightsail browser SSH works) and run:

```sh
git clone https://github.com/Pranav6886/bus-booking-platform.git
cd bus-booking-platform
cp deployment/lightsail/.env.example deployment/lightsail/.env
```

Edit `deployment/lightsail/.env` on the server:

1. `API_DOMAIN=api.<static-ip-with-dots-replaced>.sslip.io` (for example, IP `203.0.113.42` becomes `api.203-0-113-42.sslip.io`).
2. Keep `FRONTEND_URL` set to the Vercel production URL.
3. Replace all four sample secrets with unique random values. Generate each with `openssl rand -hex 32`; do not commit or paste them into chat.

Then start the services and apply schema migrations:

```sh
docker compose --env-file deployment/lightsail/.env -f deployment/lightsail/compose.yaml up -d --build
docker compose --env-file deployment/lightsail/.env -f deployment/lightsail/compose.yaml exec api alembic upgrade head
```

For a small test fleet, seed three fictional operators, each with two buses, for 14 days of synthetic trips, then add the shared Mumbai–Lonavala–Pune comparison services with modest operator fare differences:

```sh
docker compose --env-file deployment/lightsail/.env -f deployment/lightsail/compose.yaml exec api python scripts/seed_data.py --apply --operators 3 --buses-per-operator 2 --days 14
docker compose --env-file deployment/lightsail/.env -f deployment/lightsail/compose.yaml exec api python scripts/seed_local_demo.py --apply --days 14
```

`SEED_DEMO_OWNER_PASSWORD` is used by the synthetic operator accounts. Keep it secret. Create the platform admin interactively:

```sh
docker compose --env-file deployment/lightsail/.env -f deployment/lightsail/compose.yaml exec api python scripts/create_admin.py
```

Once Caddy finishes obtaining its certificate, check `https://<API_DOMAIN>/health` and `https://<API_DOMAIN>/health/database`.

## Connect Vercel to the API

In Vercel, open the GoBus project → **Settings** → **Environment Variables**. Add `VITE_API_BASE_URL` with value `https://<API_DOMAIN>/api/v1` for Production (and Preview if wanted), then redeploy the Production deployment. Vite reads this setting at build time, so adding it without redeploying does not update the existing site.

## Demo data and production limits

The cloud database starts empty. Run only an intentionally small synthetic demo seed on the server after schema migration; do not import the local database wholesale. Create a unique administrator password on the server using the repository's admin creation script. Demo payment handling is simulated and must not be used for real payments. Local filesystem uploads live on the instance disk and should be backed up before relying on them.
