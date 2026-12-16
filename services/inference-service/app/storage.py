"""Lectura de modelos desde S3 (MinIO en local, S3 real en AWS) detrás de una interfaz."""
from typing import Protocol

import boto3
from botocore.client import Config

from .config import Settings


class Storage(Protocol):
    def get(self, bucket: str, key: str) -> bytes: ...


class S3Storage:
    def __init__(self, settings: Settings):
        self._client = boto3.client(
            "s3",
            endpoint_url=settings.s3_endpoint_url,
            aws_access_key_id=settings.s3_access_key,
            aws_secret_access_key=settings.s3_secret_key,
            region_name=settings.s3_region,
            config=Config(signature_version="s3v4", s3={"addressing_style": "path"}),
        )

    def get(self, bucket: str, key: str) -> bytes:
        return self._client.get_object(Bucket=bucket, Key=key)["Body"].read()
