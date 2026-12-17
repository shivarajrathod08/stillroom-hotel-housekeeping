from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

from app.domain.enums import ArrivalPriority, RoomStatus, TaskStatus, TaskType
from app.models.room import utc_now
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
    arrival_priority: ArrivalPriority | None
    active_task: BoardActiveTaskItem | None


class BoardService:
    def __init__(
        self,
        room_repository: RoomRepository,
        hotel_timezone: str = "UTC",
        now_provider: Callable[[], datetime] | None = None,
    ) -> None:
        self.room_repository = room_repository
        self._hotel_timezone = ZoneInfo(hotel_timezone)
        self._now_provider = now_provider or utc_now

    def get_board(self) -> list[BoardRoomItem]:
        rows = self.room_repository.list_board_rows()
        hotel_today = self._current_hotel_date()
        items = [self._to_board_room_item(row, hotel_today) for row in rows]
        return sorted(items, key=lambda item: self._sort_key(item, hotel_today))

    def _current_hotel_date(self) -> date:
        current = self._now_provider()
        if current.tzinfo is None:
            current = current.replace(tzinfo=timezone.utc)
        return current.astimezone(self._hotel_timezone).date()

    def _determine_arrival_priority(
        self,
        status: RoomStatus,
        arrival_date: date | None,
        hotel_today: date,
    ) -> ArrivalPriority | None:
        if status != RoomStatus.DIRTY:
            return None
        if arrival_date == hotel_today:
            return ArrivalPriority.ARRIVING_TODAY
        if arrival_date is not None and arrival_date > hotel_today:
            return ArrivalPriority.UPCOMING_ARRIVAL
        return ArrivalPriority.NO_SCHEDULED_ARRIVAL

    def _sort_key(
        self,
        item: BoardRoomItem,
        hotel_today: date,
    ) -> tuple[int, date, str]:
        if item.status == RoomStatus.DIRTY:
            if item.arrival_priority == ArrivalPriority.ARRIVING_TODAY:
                return (0, hotel_today, item.room_number)
            if (
                item.arrival_priority == ArrivalPriority.UPCOMING_ARRIVAL
                and item.arrival_date is not None
            ):
                return (1, item.arrival_date, item.room_number)
            return (2, item.arrival_date or date.max, item.room_number)
        if item.status == RoomStatus.OCCUPIED:
            return (3, item.arrival_date or date.max, item.room_number)
        return (4, item.arrival_date or date.max, item.room_number)

    def _to_board_room_item(
        self,
        row: BoardRow,
        hotel_today: date,
    ) -> BoardRoomItem:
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
            arrival_priority=self._determine_arrival_priority(
                row.room.status,
                row.room.arrival_date,
                hotel_today,
            ),
            active_task=active_task,
        )
