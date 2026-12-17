from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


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
    excluded_count: int = 0
    edited_count: int = 0


class DatasetDetail(DatasetOut):
    excluded_rows: list[int] = []
    # fila -> {columna: valor corregido}
    edits: dict[int, dict[str, str]] = {}


class RowOut(BaseModel):
    index: int
    values: list[str]
    excluded: bool
    originals: dict[str, str] = {}


class RowsPage(BaseModel):
    columns: list[str]
    total: int
    offset: int
    limit: int
    rows: list[RowOut]


class ExclusionChange(BaseModel):
    rows: list[int] = Field(min_length=1, max_length=10_000)
    excluded: bool


class ExclusionResult(BaseModel):
    excluded_count: int


class CellChange(BaseModel):
    row: int = Field(ge=0)
    column: str
    # null deshace la corrección y deja el valor original
    value: str | None = Field(max_length=10_000)


class EditResult(BaseModel):
    edited_count: int
