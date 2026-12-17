import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool

from app.config import Settings
from app.datasets_client import DatasetsUnavailable
from app.db import init_db, make_session_factory
from app.main import create_app

DATASET_ID = "11111111-1111-1111-1111-111111111111"

SALUDOS = ["hola buenos dias", "buenas tardes", "hola que tal", "saludos a todos", "hola amigo",
           "buenos dias equipo", "buenas noches", "hola de nuevo"]
ADIOS = ["adios hasta luego", "nos vemos manana", "chao me voy", "hasta pronto", "adios amigo",
         "me despido ya", "hasta la proxima", "chao chao"]
CSV = ("texto,categoria\n" + "".join(f"{t},saludo\n" for t in SALUDOS)
       + "".join(f"{t},despedida\n" for t in ADIOS)).encode()


class FakeStorage:
    def __init__(self):
        self.files = {("datasets", "d.csv"): CSV}

    def ensure_bucket(self, bucket):
        pass

    def get(self, bucket, key):
        return self.files[(bucket, key)]

    def put(self, bucket, key, data):
        self.files[(bucket, key)] = data


class FakeBroker:
    def __init__(self):
        self.jobs, self.events, self.broken = [], [], False

    def publish_job(self, job_id, algorithm):
        if self.broken:
            raise ConnectionError("sin cola")
        self.jobs.append(job_id)

    def publish_model_trained(self, event):
        self.events.append(event)


class FakeDatasets:
    down = False
    excluded: list = []
    edits: dict = {}

    def get(self, dataset_id):
        if self.down:
            raise DatasetsUnavailable("caído")
        if dataset_id != DATASET_ID:
            return None
        return {"storage_bucket": "datasets", "storage_key": "d.csv", "delimiter": ",",
                "columns": [{"name": "texto"}, {"name": "categoria"}],
                "excluded_rows": self.excluded, "edits": self.edits}


@pytest.fixture
def storage():
    return FakeStorage()


@pytest.fixture
def broker():
    return FakeBroker()


@pytest.fixture
def datasets():
    return FakeDatasets()


@pytest.fixture
def engine():
    engine = create_engine("sqlite://", poolclass=StaticPool,
                           connect_args={"check_same_thread": False})
    init_db(engine)
    return engine


@pytest.fixture
def Session(engine):
    return make_session_factory(engine)


@pytest.fixture
def client(broker, datasets, engine):
    with TestClient(create_app(Settings(), broker=broker, datasets=datasets, engine=engine)) as c:
        yield c
