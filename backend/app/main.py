from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_db

from app.api.auth import router as auth_router
from app.api.operators import router as operators_router
from app.api.admin import router as admin_router
from app.api.buses import router as buses_router
from app.api.routes import router as routes_router
from app.api.stops import router as stops_router
from app.api.trips import router as trips_router
from app.api.bookings import router as bookings_router, operator_router as operator_bookings_router
from app.api.payments import router as payments_router
from app.api.cancellations import router as cancellations_router
from app.api.refunds import router as refunds_router
from app.api.operator_management import router as operator_management_router

app = FastAPI(
    title=settings.APP_NAME,
    description="Multi-Operator Bus Reservation System",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5173",
        "http://localhost:5173",
        settings.FRONTEND_URL,
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(admin_router, prefix=settings.API_V1_PREFIX)
app.include_router(auth_router, prefix=settings.API_V1_PREFIX)
app.include_router(operators_router, prefix=settings.API_V1_PREFIX)
app.include_router(buses_router, prefix=settings.API_V1_PREFIX)
app.include_router(routes_router, prefix=settings.API_V1_PREFIX)
app.include_router(stops_router, prefix=settings.API_V1_PREFIX)
app.include_router(trips_router, prefix=settings.API_V1_PREFIX)
app.include_router(bookings_router, prefix=settings.API_V1_PREFIX)
app.include_router(operator_bookings_router, prefix=settings.API_V1_PREFIX)
app.include_router(payments_router, prefix=settings.API_V1_PREFIX)
app.include_router(cancellations_router, prefix=settings.API_V1_PREFIX)
app.include_router(refunds_router, prefix=settings.API_V1_PREFIX)
app.include_router(operator_management_router, prefix=settings.API_V1_PREFIX)


@app.get("/")
def home():
    return {
        "message": "Welcome to Bus Booking Platform",
        "status": "Backend is running successfully",
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "application": settings.APP_NAME,
    }


@app.get("/health/database")
def database_health(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        return {
            "status": "healthy",
            "database": settings.DB_NAME,
            "connection": "successful",
        }
    except Exception:
        return {
            "status": "unhealthy",
            "connection": "failed",
        }
