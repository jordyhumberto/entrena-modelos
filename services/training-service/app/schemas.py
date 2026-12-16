import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


class JobCreate(BaseModel):
    dataset_id: uuid.UUID
    text_column: str
    label_column: str
    algorithm: Literal["logreg", "transformer"] = "logreg"
    # La GPU solo sirve para "transformer"; "auto" usa la GPU si el worker la tiene.
    device: Literal["cpu", "auto", "gpu"] = "auto"


class JobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    status: str
    dataset_id: str
    text_column: str
    label_column: str
    algorithm: str
    device: str
    metrics: dict | None
    labels: list[str] | None
    model_bucket: str | None
    model_key: str | None
    error: str | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
