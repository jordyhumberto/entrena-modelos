"""Tabla de entrenamientos. Solo este servicio la lee y la escribe."""
import time
import uuid
from datetime import datetime, timezone

from sqlalchemy import JSON, DateTime, String, Text, create_engine, inspect, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

QUEUED, RUNNING, DONE, FAILED = "queued", "running", "done", "failed"


def now() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class Job(Base):
    __tablename__ = "jobs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    status: Mapped[str] = mapped_column(String(10), default=QUEUED, index=True)
    dataset_id: Mapped[str] = mapped_column(String(36))
    # Copia de lo necesario del dataset: el worker no depende de datasets-service para entrenar.
    dataset_bucket: Mapped[str] = mapped_column(String(100))
    dataset_key: Mapped[str] = mapped_column(String(300))
    delimiter: Mapped[str] = mapped_column(String(1))
    text_column: Mapped[str] = mapped_column(String(200))
    label_column: Mapped[str] = mapped_column(String(200))
    # Filas que el usuario excluyó al pedir el entrenamiento: queda guardado con qué datos se hizo.
    excluded_rows: Mapped[list | None] = mapped_column(JSON, default=None)
    # Correcciones de celdas {fila: {columna: valor}} vigentes al pedir el entrenamiento.
    edits: Mapped[dict | None] = mapped_column(JSON, default=None)
    algorithm: Mapped[str] = mapped_column(String(30))
    device: Mapped[str] = mapped_column(String(10))
    metrics: Mapped[dict | None] = mapped_column(JSON, default=None)
    labels: Mapped[list | None] = mapped_column(JSON, default=None)
    model_bucket: Mapped[str | None] = mapped_column(String(100), default=None)
    model_key: Mapped[str | None] = mapped_column(String(300), default=None)
    error: Mapped[str | None] = mapped_column(Text, default=None)
    # Identifica al worker que tiene el trabajo: solo él puede escribir el resultado.
    worker_token: Mapped[str | None] = mapped_column(String(36), default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)


def make_engine(url: str) -> Engine:
    return create_engine(url, pool_pre_ping=True)


def make_session_factory(engine: Engine) -> sessionmaker:
    return sessionmaker(engine, expire_on_commit=False)


def add_missing_columns(engine: Engine) -> None:
    """Añade a tablas ya creadas las columnas nuevas (hasta que haya migraciones con Alembic)."""
    existing = {c["name"] for c in inspect(engine).get_columns("jobs")}
    for column in Job.__table__.columns:
        if column.name in existing:
            continue
        if not column.nullable:
            raise RuntimeError(f"La columna nueva {column.name} debe aceptar nulos o necesita una migración")
        with engine.begin() as conn:
            conn.execute(text(f"ALTER TABLE jobs ADD COLUMN {column.name} {column.type.compile(engine.dialect)}"))


def init_db(engine: Engine, attempts: int = 5) -> None:
    """Crea las tablas. Reintenta porque la API y los workers pueden arrancar a la vez."""
    for attempt in range(1, attempts + 1):
        try:
            Base.metadata.create_all(engine)
            add_missing_columns(engine)
            return
        except Exception:
            if attempt == attempts:
                raise
            time.sleep(1)
