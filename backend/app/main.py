from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.board import router as board_router
from app.api.v1.booking_events import router as booking_events_router
from app.api.v1.cleaners import router as cleaners_router
from app.api.v1.guest_requests import router as guest_requests_router
from app.api.v1.health import router as health_router
from app.api.v1.rooms import router as rooms_router
from app.api.v1.tasks import router as tasks_router
from app.core.config import get_settings
from app.core.error_handlers import register_exception_handlers


def create_app() -> FastAPI:
    settings = get_settings()
    application = FastAPI(title="Stillroom API", version="0.1.0")
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.parsed_cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    register_exception_handlers(application)
    application.include_router(health_router, prefix="/api/v1")
    application.include_router(board_router, prefix="/api/v1")
    application.include_router(rooms_router, prefix="/api/v1")
    application.include_router(cleaners_router, prefix="/api/v1")
    application.include_router(tasks_router, prefix="/api/v1")
    application.include_router(guest_requests_router, prefix="/api/v1")
    application.include_router(booking_events_router, prefix="/api/v1")
    return application


app = create_app()
