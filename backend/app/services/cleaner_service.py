from app.models.cleaner import Cleaner
from app.repositories.cleaner_repository import CleanerRepository


class CleanerService:
    def __init__(self, cleaner_repository: CleanerRepository) -> None:
        self.cleaner_repository = cleaner_repository

    def list_active_cleaners(self) -> list[Cleaner]:
        return self.cleaner_repository.list_active()
