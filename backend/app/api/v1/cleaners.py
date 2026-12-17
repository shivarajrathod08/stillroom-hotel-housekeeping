from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.repositories.cleaner_repository import CleanerRepository
from app.schemas.cleaner import CleanerResponse
from app.schemas.error import ErrorResponse
from app.services.cleaner_service import CleanerService

router = APIRouter(prefix="/cleaners", tags=["cleaners"])


def get_cleaner_service(db: Session = Depends(get_db)) -> CleanerService:
    return CleanerService(CleanerRepository(db))


@router.get(
    "",
    response_model=list[CleanerResponse],
    responses={
        500: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
    },
)
def list_cleaners(
    cleaner_service: CleanerService = Depends(get_cleaner_service),
) -> list[CleanerResponse]:
    cleaners = cleaner_service.list_active_cleaners()
    return [CleanerResponse.model_validate(cleaner) for cleaner in cleaners]
