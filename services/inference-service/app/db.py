"""Catálogo de modelos disponibles. Solo este servicio lo lee y lo escribe."""
import time
from datetime import datetime, timezone

from sqlalchemy import JSON, DateTime, String, create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker


class Base(DeclarativeBase):
    pass


class Model(Base):
    __tablename__ = "models"

    # Es el mismo id del entrenamiento que lo produjo.
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    bucket: Mapped[str] = mapped_column(String(100))
    key: Mapped[str] = mapped_column(String(300))
    labels: Mapped[list] = mapped_column(JSON)
    algorithm: Mapped[str] = mapped_column(String(30))
    metrics: Mapped[dict | None] = mapped_column(JSON, default=None)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )


def make_engine(url: str) -> Engine:
    return create_engine(url, pool_pre_ping=True)


def make_session_factory(engine: Engine) -> sessionmaker:
    return sessionmaker(engine, expire_on_commit=False)


def init_db(engine: Engine, attempts: int = 5) -> None:
    """Crea las tablas. Reintenta porque la API y el consumidor arrancan a la vez."""
    for attempt in range(1, attempts + 1):
        try:
            Base.metadata.create_all(engine)
            return
        except Exception:
            if attempt == attempts:
                raise
            time.sleep(1)
