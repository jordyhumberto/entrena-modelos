"""Configuración del servicio, leída de variables de entorno."""
import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    database_url: str = "sqlite:///./models.db"
    rabbitmq_url: str = "amqp://guest:guest@localhost:5672/"
    s3_endpoint_url: str | None = None
    s3_access_key: str | None = None
    s3_secret_key: str | None = None
    s3_region: str = "us-east-1"
    models_bucket: str = "models"
    # Cuántos modelos se mantienen cargados en memoria por copia del servicio.
    model_cache_size: int = 5
    # Límites de la clasificación de archivos.
    max_batch_rows: int = 2000
    max_batch_mb: int = 5

    @classmethod
    def from_env(cls) -> "Settings":
        d = cls()
        return cls(
            database_url=os.getenv("DATABASE_URL", d.database_url),
            rabbitmq_url=os.getenv("RABBITMQ_URL", d.rabbitmq_url),
            s3_endpoint_url=os.getenv("S3_ENDPOINT_URL") or None,
            s3_access_key=os.getenv("S3_ACCESS_KEY") or None,
            s3_secret_key=os.getenv("S3_SECRET_KEY") or None,
            s3_region=os.getenv("S3_REGION", d.s3_region),
            models_bucket=os.getenv("MODELS_BUCKET", d.models_bucket),
            model_cache_size=int(os.getenv("MODEL_CACHE_SIZE", d.model_cache_size)),
            max_batch_rows=int(os.getenv("MAX_BATCH_ROWS", d.max_batch_rows)),
            max_batch_mb=int(os.getenv("MAX_BATCH_MB", d.max_batch_mb)),
        )
