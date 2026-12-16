from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.cleaner import Cleaner


class CleanerRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_active(self) -> list[Cleaner]:
        statement = (
            select(Cleaner)
            .where(Cleaner.active.is_(True))
            .order_by(Cleaner.name.asc())
        )
        return list(self.db.scalars(statement).all())

    def get_by_id(self, cleaner_id: int) -> Cleaner | None:
        statement = select(Cleaner).where(Cleaner.id == cleaner_id)
        return self.db.scalar(statement)
