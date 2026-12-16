from datetime import datetime

from pydantic import BaseModel, ConfigDict


class CleanerResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    active: bool
    created_at: datetime
    updated_at: datetime
