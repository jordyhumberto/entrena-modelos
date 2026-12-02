"""datasets-service: sube, valida, guarda y lista datasets (CSV)."""
import uuid
from contextlib import asynccontextmanager
from dataclasses import asdict

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.engine import Engine

from .config import Settings
from .csv_validation import InvalidCsv, validate_csv
from .db import Base, Dataset, make_engine, make_session_factory
from .schemas import DatasetOut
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
            raise HTTPException(422, "El archivo debe tener extensión .csv")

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

    @app.get("/datasets", response_model=list[DatasetOut])
    def list_datasets(limit: int = 50, offset: int = 0) -> list[Dataset]:
        limit = max(1, min(limit, 200))
        with Session() as db:
            q = select(Dataset).order_by(Dataset.created_at.desc()).limit(limit).offset(max(offset, 0))
            return list(db.scalars(q))

    @app.get("/datasets/{dataset_id}", response_model=DatasetOut)
    def get_dataset(dataset_id: str) -> Dataset:
        with Session() as db:
            dataset = db.get(Dataset, dataset_id)
        if dataset is None:
            raise HTTPException(404, "Dataset no encontrado")
        return dataset

    @app.delete("/datasets/{dataset_id}", status_code=204)
    def delete_dataset(dataset_id: str) -> None:
        with Session() as db:
            dataset = db.get(Dataset, dataset_id)
            if dataset is None:
                raise HTTPException(404, "Dataset no encontrado")
            storage.delete(dataset.storage_key)
            db.delete(dataset)
            db.commit()

    return app


app = create_app()
