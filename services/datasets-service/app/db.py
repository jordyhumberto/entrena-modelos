"""Conexión a la base de datos y modelo de tabla."""
import uuid
from datetime import datetime, timezone

from sqlalchemy import JSON, BigInteger, DateTime, Integer, String, Text, create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker


class Base(DeclarativeBase):
    pass


class Dataset(Base):
    __tablename__ = "datasets"

    # UUID en vez de número: sirve aunque haya varias copias del servicio creando filas.
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name: Mapped[str] = mapped_column(String(200))
    original_filename: Mapped[str] = mapped_column(String(300))
    storage_bucket: Mapped[str] = mapped_column(String(100))
    storage_key: Mapped[str] = mapped_column(String(300))
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    row_count: Mapped[int] = mapped_column(Integer)
    delimiter: Mapped[str] = mapped_column(String(1))
    columns: Mapped[list] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )


class ExcludedRow(Base):
    """Fila del CSV que el usuario no quiere usar para entrenar (se puede volver a incluir)."""

    __tablename__ = "excluded_rows"

    dataset_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    row_index: Mapped[int] = mapped_column(Integer, primary_key=True)


class CellEdit(Base):
    """Corrección de una celda. El CSV original no se toca: esto se aplica por encima."""

    __tablename__ = "cell_edits"

    dataset_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    row_index: Mapped[int] = mapped_column(Integer, primary_key=True)
    column: Mapped[str] = mapped_column(String(200), primary_key=True)
    value: Mapped[str] = mapped_column(Text)


def make_engine(url: str) -> Engine:
    return create_engine(url, pool_pre_ping=True)


def make_session_factory(engine: Engine) -> sessionmaker:
    return sessionmaker(engine, expire_on_commit=False)
