from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.core.database import check_database_connection, get_db
from app.schemas.health import HealthResponse

router = APIRouter(tags=["health"])


@router.get(
    "/health",
    response_model=HealthResponse,
    responses={503: {"model": HealthResponse}},
)
def get_health(db: Session = Depends(get_db)) -> HealthResponse | JSONResponse:
    if check_database_connection(db):
        return HealthResponse(status="ok", database="connected")
    payload = HealthResponse(status="degraded", database="disconnected")
    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content=payload.model_dump(),
    )
