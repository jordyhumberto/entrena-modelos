"""Almacenamiento de archivos detrás de una interfaz.

El servicio solo conoce `Storage`. Hoy la implementación habla S3 con MinIO;
en AWS será el mismo código contra S3 real, cambiando solo la configuración.
"""
from typing import BinaryIO, Protocol

import boto3
from botocore.client import Config
from botocore.exceptions import ClientError

from .config import Settings


class Storage(Protocol):
    bucket: str

    def ensure_ready(self) -> None: ...
    def put(self, key: str, fileobj: BinaryIO, content_type: str) -> None: ...
    def get(self, key: str) -> bytes: ...
    def delete(self, key: str) -> None: ...


class S3Storage:
    def __init__(self, settings: Settings):
        self.bucket = settings.s3_bucket
        self._region = settings.s3_region
        self._custom_endpoint = settings.s3_endpoint_url is not None
        self._client = boto3.client(
            "s3",
            endpoint_url=settings.s3_endpoint_url,
            aws_access_key_id=settings.s3_access_key,
            aws_secret_access_key=settings.s3_secret_key,
            region_name=settings.s3_region,
            config=Config(signature_version="s3v4", s3={"addressing_style": "path"}),
        )

    def ensure_ready(self) -> None:
        """Crea el bucket si no existe."""
        try:
            self._client.head_bucket(Bucket=self.bucket)
        except ClientError as e:
            if e.response["Error"]["Code"] not in ("404", "NoSuchBucket", "NotFound"):
                raise
            args = {"Bucket": self.bucket}
            if self._region != "us-east-1" and not self._custom_endpoint:
                args["CreateBucketConfiguration"] = {"LocationConstraint": self._region}
            self._client.create_bucket(**args)

    def put(self, key: str, fileobj: BinaryIO, content_type: str) -> None:
        self._client.upload_fileobj(fileobj, self.bucket, key,
                                    ExtraArgs={"ContentType": content_type})

    def get(self, key: str) -> bytes:
        return self._client.get_object(Bucket=self.bucket, Key=key)["Body"].read()

    def delete(self, key: str) -> None:
        self._client.delete_object(Bucket=self.bucket, Key=key)
