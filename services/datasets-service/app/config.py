"""Configuración del servicio, leída de variables de entorno."""
import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    # En local: PostgreSQL de Docker. En AWS: la URL de RDS. Solo cambia esta variable.
    database_url: str = "sqlite:///./datasets.db"
    # Almacenamiento compatible con S3. En AWS se deja vacío el endpoint.
    s3_endpoint_url: str | None = None
    s3_access_key: str | None = None
    s3_secret_key: str | None = None
    s3_bucket: str = "datasets"
    s3_region: str = "us-east-1"
    max_upload_mb: int = 50

    @classmethod
    def from_env(cls) -> "Settings":
        d = cls()
        return cls(
            database_url=os.getenv("DATABASE_URL", d.database_url),
            s3_endpoint_url=os.getenv("S3_ENDPOINT_URL") or None,
            s3_access_key=os.getenv("S3_ACCESS_KEY") or None,
            s3_secret_key=os.getenv("S3_SECRET_KEY") or None,
            s3_bucket=os.getenv("S3_BUCKET", d.s3_bucket),
            s3_region=os.getenv("S3_REGION", d.s3_region),
            max_upload_mb=int(os.getenv("MAX_UPLOAD_MB", d.max_upload_mb)),
        )
