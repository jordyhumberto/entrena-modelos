"""datasets-service: sube, valida, guarda y lista datasets (CSV)."""
import uuid
from contextlib import asynccontextmanager
from dataclasses import asdict

from typing import Literal

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from sqlalchemy import delete, func, select
from sqlalchemy.engine import Engine

from .config import Settings
from .csv_validation import InvalidCsv, validate_csv
from .db import Base, CellEdit, Dataset, ExcludedRow, make_engine, make_session_factory
from .rows import original_cell, read_page, valid_indices
from .schemas import (CellChange, DatasetDetail, EditResult, DatasetOut, ExclusionChange, ExclusionResult,
                      RowOut, RowsPage)
from .storage import S3Storage, Storage


def create_app(
    settings: Settings | None = None,
    storage: Storage | None = None,
    engine: Engine | None = None,
) -> FastAPI:
    """`storage` y `engine` se pueden inyectar para las pruebas."""
    settings = settings or Settings.from_env()
    storage = storage or S3Storage(settings)
    engine = engine or make_engine(settings.database_url)
    Session = make_session_factory(engine)
    max_bytes = settings.max_upload_mb * 1024 * 1024

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        Base.metadata.create_all(engine)  # TODO: migraciones (Alembic) cuando el esquema cambie
        storage.ensure_ready()
        yield

    app = FastAPI(title="datasets-service", lifespan=lifespan)

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok"}

    @app.post("/datasets", response_model=DatasetOut, status_code=201)
    def upload_dataset(file: UploadFile = File(...), name: str | None = Form(None)) -> Dataset:
        filename = file.filename or "dataset.csv"
        if not filename.lower().endswith(".csv"):
            raise HTTPException(422, "El archivo debe ser un .csv. Si es un Excel, usa Archivo → Guardar como → CSV UTF-8.")

        f = file.file
        f.seek(0, 2)
        size = f.tell()
        if size > max_bytes:
            raise HTTPException(413, f"El archivo supera el máximo de {settings.max_upload_mb} MB")
        if size == 0:
            raise HTTPException(422, "El archivo está vacío.")

        try:
            info = validate_csv(f)
        except InvalidCsv as e:
            raise HTTPException(422, str(e)) from None

        dataset_id = str(uuid.uuid4())
        key = f"datasets/{dataset_id}/data.csv"
        f.seek(0)
        storage.put(key, f, "text/csv")

        dataset = Dataset(
            id=dataset_id,
            name=(name or filename.rsplit(".", 1)[0]).strip()[:200] or "dataset",
            original_filename=filename[:300],
            storage_bucket=storage.bucket,
            storage_key=key,
            size_bytes=size,
            row_count=info.row_count,
            delimiter=info.delimiter,
            columns=[asdict(c) for c in info.columns],
        )
        try:
            with Session() as db:
                db.add(dataset)
                db.commit()
        except Exception:
            storage.delete(key)  # no dejar archivos huérfanos si falla la base
            raise
        return dataset

    def find(dataset_id: str) -> Dataset:
        with Session() as db:
            dataset = db.get(Dataset, dataset_id)
        if dataset is None:
            raise HTTPException(404, "Dataset no encontrado")
        return dataset

    def excluded_set(dataset_id: str) -> set[int]:
        with Session() as db:
            return set(db.scalars(select(ExcludedRow.row_index).where(ExcludedRow.dataset_id == dataset_id)))

    def edits_of(dataset_id: str) -> dict[int, dict[str, str]]:
        with Session() as db:
            found = db.scalars(select(CellEdit).where(CellEdit.dataset_id == dataset_id))
            result: dict[int, dict[str, str]] = {}
            for e in found:
                result.setdefault(e.row_index, {})[e.column] = e.value
        return result

    @app.get("/datasets", response_model=list[DatasetOut])
    def list_datasets(limit: int = 50, offset: int = 0) -> list[DatasetOut]:
        limit = max(1, min(limit, 200))
        with Session() as db:
            q = select(Dataset).order_by(Dataset.created_at.desc()).limit(limit).offset(max(offset, 0))
            datasets = list(db.scalars(q))
            counts = dict(db.execute(
                select(ExcludedRow.dataset_id, func.count()).group_by(ExcludedRow.dataset_id)
            ).tuples().all())
            edited = dict(db.execute(
                select(CellEdit.dataset_id, func.count()).group_by(CellEdit.dataset_id)
            ).tuples().all())
        return [DatasetOut.model_validate(d).model_copy(update={
                    "excluded_count": counts.get(d.id, 0), "edited_count": edited.get(d.id, 0)})
                for d in datasets]

    @app.get("/datasets/{dataset_id}", response_model=DatasetDetail)
    def get_dataset(dataset_id: str) -> DatasetDetail:
        dataset, excluded, edits = find(dataset_id), sorted(excluded_set(dataset_id)), edits_of(dataset_id)
        return DatasetDetail.model_validate(dataset).model_copy(update={
            "excluded_count": len(excluded), "excluded_rows": excluded,
            "edits": edits, "edited_count": sum(len(c) for c in edits.values())})

    @app.get("/datasets/{dataset_id}/rows", response_model=RowsPage)
    def list_rows(dataset_id: str, offset: int = 0, limit: int = 50, q: str = "",
                  view: Literal["all", "included", "excluded"] = "all") -> RowsPage:
        dataset = find(dataset_id)
        limit, offset = max(1, min(limit, 200)), max(offset, 0)
        data = storage.get(dataset.storage_key)
        columns, total, rows = read_page(data, dataset.delimiter, excluded_set(dataset_id), edits_of(dataset_id),
                                         view=view, q=q, offset=offset, limit=limit)
        return RowsPage(columns=columns, total=total, offset=offset, limit=limit,
                        rows=[RowOut(index=r.index, values=r.values, excluded=r.excluded, originals=r.originals)
                              for r in rows])

    @app.post("/datasets/{dataset_id}/exclusions", response_model=ExclusionResult)
    def change_exclusions(dataset_id: str, body: ExclusionChange) -> ExclusionResult:
        """Excluye o vuelve a incluir filas. Repetir la misma petición no cambia nada."""
        dataset = find(dataset_id)
        rows = set(body.rows)
        unknown = rows - valid_indices(storage.get(dataset.storage_key), dataset.delimiter)
        if unknown:
            raise HTTPException(422, f"Filas que no existen: {sorted(unknown)[:10]}")
        with Session() as db:
            if body.excluded:
                already = set(db.scalars(select(ExcludedRow.row_index).where(
                    ExcludedRow.dataset_id == dataset_id, ExcludedRow.row_index.in_(rows))))
                db.add_all(ExcludedRow(dataset_id=dataset_id, row_index=i) for i in rows - already)
            else:
                db.execute(delete(ExcludedRow).where(
                    ExcludedRow.dataset_id == dataset_id, ExcludedRow.row_index.in_(rows)))
            db.commit()
            count = db.scalar(select(func.count()).select_from(ExcludedRow)
                              .where(ExcludedRow.dataset_id == dataset_id))
        return ExclusionResult(excluded_count=count)

    @app.put("/datasets/{dataset_id}/edits", response_model=EditResult)
    def edit_cell(dataset_id: str, body: CellChange) -> EditResult:
        """Corrige una celda sin tocar el CSV. Con `value` nulo (o igual al original) se deshace."""
        dataset = find(dataset_id)
        if body.column not in [c["name"] for c in dataset.columns]:
            raise HTTPException(422, f"La columna '{body.column}' no existe")
        data = storage.get(dataset.storage_key)
        if body.row not in valid_indices(data, dataset.delimiter):
            raise HTTPException(422, f"La fila {body.row} no existe")
        revert = body.value is None or body.value == original_cell(data, dataset.delimiter, body.row, body.column)
        with Session() as db:
            current = db.get(CellEdit, (dataset_id, body.row, body.column))
            if revert and current:
                db.delete(current)
            elif not revert and current:
                current.value = body.value
            elif not revert:
                db.add(CellEdit(dataset_id=dataset_id, row_index=body.row, column=body.column, value=body.value))
            db.commit()
            count = db.scalar(select(func.count()).select_from(CellEdit).where(CellEdit.dataset_id == dataset_id))
        return EditResult(edited_count=count)

    @app.delete("/datasets/{dataset_id}/edits", response_model=EditResult)
    def revert_all_edits(dataset_id: str) -> EditResult:
        find(dataset_id)
        with Session() as db:
            db.execute(delete(CellEdit).where(CellEdit.dataset_id == dataset_id))
            db.commit()
        return EditResult(edited_count=0)

    @app.delete("/datasets/{dataset_id}/exclusions", response_model=ExclusionResult)
    def restore_all(dataset_id: str) -> ExclusionResult:
        find(dataset_id)
        with Session() as db:
            db.execute(delete(ExcludedRow).where(ExcludedRow.dataset_id == dataset_id))
            db.commit()
        return ExclusionResult(excluded_count=0)

    @app.delete("/datasets/{dataset_id}", status_code=204)
    def delete_dataset(dataset_id: str) -> None:
        with Session() as db:
            dataset = db.get(Dataset, dataset_id)
            if dataset is None:
                raise HTTPException(404, "Dataset no encontrado")
            storage.delete(dataset.storage_key)
            db.execute(delete(ExcludedRow).where(ExcludedRow.dataset_id == dataset_id))
            db.execute(delete(CellEdit).where(CellEdit.dataset_id == dataset_id))
            db.delete(dataset)
            db.commit()

    return app


app = create_app()
