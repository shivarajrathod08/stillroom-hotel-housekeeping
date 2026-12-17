from enum import Enum


class RoomStatus(str, Enum):
    OCCUPIED = "OCCUPIED"
    DIRTY = "DIRTY"
    READY = "READY"


class TaskStatus(str, Enum):
    PENDING = "PENDING"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"


class TaskType(str, Enum):
    CHECKOUT_CLEAN = "CHECKOUT_CLEAN"
    STAYOVER_CLEAN = "STAYOVER_CLEAN"
    INSPECTION = "INSPECTION"


class GuestRequestStatus(str, Enum):
    PENDING_REVIEW = "PENDING_REVIEW"
    REVIEWED = "REVIEWED"
