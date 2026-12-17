from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.domain.enums import GuestRequestStatus
from app.models.guest_request import GuestRequest


class GuestRequestRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, request_id: int) -> GuestRequest | None:
        statement = select(GuestRequest).where(GuestRequest.id == request_id)
        return self.db.scalar(statement)

    def get_by_id_for_update(self, request_id: int) -> GuestRequest | None:
        statement = (
            select(GuestRequest)
            .where(GuestRequest.id == request_id)
            .with_for_update()
        )
        return self.db.scalar(statement)

    def list_filtered(
        self,
        status: GuestRequestStatus | None,
        room_id: int | None,
        limit: int,
        offset: int,
    ) -> tuple[list[GuestRequest], int]:
        filters = []
        if status is not None:
            filters.append(GuestRequest.status == status)
        if room_id is not None:
            filters.append(GuestRequest.room_id == room_id)

        count_statement = select(func.count()).select_from(GuestRequest)
        items_statement = select(GuestRequest)
        if filters:
            count_statement = count_statement.where(*filters)
            items_statement = items_statement.where(*filters)

        total = int(self.db.scalar(count_statement) or 0)
        items_statement = (
            items_statement.order_by(
                GuestRequest.created_at.desc(),
                GuestRequest.id.desc(),
            )
            .limit(limit)
            .offset(offset)
        )
        items = list(self.db.scalars(items_statement).all())
        return items, total

    def save(self, guest_request: GuestRequest) -> GuestRequest:
        self.db.add(guest_request)
        self.db.flush()
        self.db.refresh(guest_request)
        return guest_request

    def commit(self) -> None:
        self.db.commit()

    def rollback(self) -> None:
        self.db.rollback()
