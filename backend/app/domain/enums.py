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
    NEEDS_CLARIFICATION = "NEEDS_CLARIFICATION"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    REVIEWED = "REVIEWED"


class ReviewDecision(str, Enum):
    APPROVE = "APPROVE"
    REJECT = "REJECT"
    NEEDS_CLARIFICATION = "NEEDS_CLARIFICATION"


class CleaningPreference(str, Enum):
    CLEAN_ROOM = "CLEAN_ROOM"
    SKIP_CLEANING = "SKIP_CLEANING"
    NO_PREFERENCE = "NO_PREFERENCE"
    UNCLEAR = "UNCLEAR"


class BookingEventType(str, Enum):
    CHECK_IN = "CHECK_IN"
    CHECK_OUT = "CHECK_OUT"


class BookingEventStatus(str, Enum):
    APPLIED = "APPLIED"
    IGNORED_STALE = "IGNORED_STALE"
    REJECTED_INVALID_STATE = "REJECTED_INVALID_STATE"
