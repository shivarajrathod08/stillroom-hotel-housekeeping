from dataclasses import dataclass
from datetime import date

from app.domain.enums import RoomStatus, TaskStatus, TaskType
from app.repositories.room_repository import BoardRow, RoomRepository


@dataclass(frozen=True)
class BoardCleanerItem:
    id: int
    name: str


@dataclass(frozen=True)
class BoardActiveTaskItem:
    id: int
    task_type: TaskType
    status: TaskStatus
    cleaner: BoardCleanerItem | None


@dataclass(frozen=True)
class BoardRoomItem:
    id: int
    room_number: str
    status: RoomStatus
    arrival_date: date | None
    active_task: BoardActiveTaskItem | None


class BoardService:
    def __init__(self, room_repository: RoomRepository) -> None:
        self.room_repository = room_repository

    def get_board(self) -> list[BoardRoomItem]:
        rows = self.room_repository.list_board_rows()
        return [self._to_board_room_item(row) for row in rows]

    def _to_board_room_item(self, row: BoardRow) -> BoardRoomItem:
        active_task = None
        if (
            row.active_task is not None
            and row.active_task.status != TaskStatus.COMPLETED
        ):
            cleaner = (
                BoardCleanerItem(id=row.cleaner.id, name=row.cleaner.name)
                if row.cleaner is not None
                else None
            )
            active_task = BoardActiveTaskItem(
                id=row.active_task.id,
                task_type=row.active_task.task_type,
                status=row.active_task.status,
                cleaner=cleaner,
            )
        return BoardRoomItem(
            id=row.room.id,
            room_number=row.room.room_number,
            status=row.room.status,
            arrival_date=row.room.arrival_date,
            active_task=active_task,
        )
