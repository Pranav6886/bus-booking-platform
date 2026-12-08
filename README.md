# GoBus — Multi-Operator Bus Booking Platform

GoBus is a bus booking platform that connects passengers with multiple bus operators through a unified booking experience.

## Technology Stack

- Frontend: React, Vite, JavaScript
- Backend: Python, FastAPI
- Database: MySQL
- ORM: SQLAlchemy
- Database migrations: Alembic

## Core Features

- Multi-operator bus management
- Centralized bus and trip discovery
- Operator-specific management and booking visibility
- Bus seat selection and availability
- Passenger and booking management
- Temporary seat locking
- Demo payment workflow
- PDF ticket generation
- Role-based authentication and access

## Project Structure

- backend/ — FastAPI application, models, services, migrations and scripts
- frontend/ — React application
- .gitignore — Excludes local files and secrets

## Local Development

### Backend

1. Navigate to the backend directory.
2. Activate the Python virtual environment.
3. Install dependencies using requirements.txt.
4. Configure backend/.env using backend/.env.example as a reference.
5. Start the API with uvicorn app.main:app --reload.

### Frontend

1. Navigate to the frontend directory.
2. Install dependencies using npm install.
3. Start the development server using npm run dev.

## Demo Payment

The current payment workflow is for demonstration and testing only. It does not collect real money.

## Security

- Never commit .env files or credentials.
- Keep database passwords and JWT secrets private.
- Use strong, unique passwords for demo accounts.
- Configure production secrets through the hosting provider.

## Deployment

The planned frontend deployment uses Vercel. A separately hosted backend and managed MySQL database are required for public testing.

## Project Status

Under active development.
