"""Almacenamiento S3 (MinIO en local, S3 real en AWS) detrás de una interfaz."""
import io
from typing import Protocol

import boto3
from botocore.client import Config
from botocore.exceptions import ClientError

from .config import Settings


class Storage(Protocol):
    def ensure_bucket(self, bucket: str) -> None: ...
    def get(self, bucket: str, key: str) -> bytes: ...
    def put(self, bucket: str, key: str, data: bytes) -> None: ...


class S3Storage:
    def __init__(self, settings: Settings):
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

    def ensure_bucket(self, bucket: str) -> None:
        try:
            self._client.head_bucket(Bucket=bucket)
        except ClientError as e:
            if e.response["Error"]["Code"] not in ("404", "NoSuchBucket", "NotFound"):
                raise
            args = {"Bucket": bucket}
            if self._region != "us-east-1" and not self._custom_endpoint:
                args["CreateBucketConfiguration"] = {"LocationConstraint": self._region}
            try:
                self._client.create_bucket(**args)
            except ClientError as e2:  # otra copia del servicio lo creó primero
                if e2.response["Error"]["Code"] != "BucketAlreadyOwnedByYou":
                    raise

    def get(self, bucket: str, key: str) -> bytes:
        return self._client.get_object(Bucket=bucket, Key=key)["Body"].read()

    def put(self, bucket: str, key: str, data: bytes) -> None:
        self._client.upload_fileobj(io.BytesIO(data), bucket, key)
