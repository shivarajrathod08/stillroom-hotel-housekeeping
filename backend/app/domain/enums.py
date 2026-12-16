from enum import Enum


class RoomStatus(str, Enum):
    OCCUPIED = "OCCUPIED"
    DIRTY = "DIRTY"
    READY = "READY"
