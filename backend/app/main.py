from fastapi import FastAPI

from backend.app.api.health import router as health_router
from backend.app.api.jobs import router as jobs_router
from backend.app.api.candidates import router as candidates_router
from backend.app.api.companies import router as companies_router
from backend.app.core.config import settings

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    debug=settings.debug,
)

app.include_router(health_router)
app.include_router(jobs_router)
app.include_router(candidates_router)
app.include_router(companies_router)


@app.get("/")
def root():
    return {
        "message": "Welcome to CareerPilot AI",
        "status": "running",
    }