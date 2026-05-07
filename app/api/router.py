from fastapi import APIRouter

from app.api.routers.billings import router as billings_router
from app.api.routers.appointments import router as appointments_router
from app.api.routers.auth import router as auth_router
from app.api.routers.doctors import router as doctors_router
from app.api.routers.patients import router as patients_router
from app.api.routers.reports import router as reports_router

api_router = APIRouter()
api_router.include_router(auth_router)
api_router.include_router(appointments_router)
api_router.include_router(billings_router)
api_router.include_router(doctors_router)
api_router.include_router(patients_router)
api_router.include_router(reports_router)
