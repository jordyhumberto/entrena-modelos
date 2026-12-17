import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool

from app.config import Settings
from app.main import create_app


class FakeStorage:
    """Almacenamiento en memoria para las pruebas (sin MinIO)."""

    bucket = "test-bucket"

    def __init__(self):
        self.files: dict[str, bytes] = {}
        self.ready = False

    def ensure_ready(self):
        self.ready = True

    def put(self, key, fileobj, content_type):
        self.files[key] = fileobj.read()

    def get(self, key):
        return self.files[key]

    def delete(self, key):
        self.files.pop(key, None)


@pytest.fixture
def storage():
    return FakeStorage()


@pytest.fixture
def client(storage):
    engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    app = create_app(Settings(max_upload_mb=1), storage=storage, engine=engine)
    with TestClient(app) as c:
        yield c
