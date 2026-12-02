from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ColumnOut(BaseModel):
    name: str
    unique_count: int
    is_label_candidate: bool


class DatasetOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    original_filename: str
    size_bytes: int
    row_count: int
    delimiter: str
    columns: list[ColumnOut]
    storage_bucket: str
    storage_key: str
    created_at: datetime
