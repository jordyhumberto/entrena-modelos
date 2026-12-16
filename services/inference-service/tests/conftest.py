import io
import json

import joblib
import pytest
from fastapi.testclient import TestClient
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool

from app.config import Settings
from app.db import init_db, make_session_factory
from app.main import create_app

MODEL_ID = "22222222-2222-2222-2222-222222222222"
KEY = f"models/{MODEL_ID}/t.joblib"

TEXTS = ["hola buenos dias", "buenas tardes", "hola que tal", "adios hasta luego",
         "nos vemos manana", "chao me voy"]
LABELS = ["saludo"] * 3 + ["despedida"] * 3


def model_bytes() -> bytes:
    pipeline = Pipeline([("tfidf", TfidfVectorizer()), ("clf", LogisticRegression())])
    buffer = io.BytesIO()
    joblib.dump(pipeline.fit(TEXTS, LABELS), buffer)
    return buffer.getvalue()


def event(**changes) -> bytes:
    data = {"model_id": MODEL_ID, "bucket": "models", "key": KEY,
            "labels": ["despedida", "saludo"], "algorithm": "logreg",
            "metrics": {"accuracy": 0.9}}
    return json.dumps(data | changes).encode()


class FakeStorage:
    def __init__(self):
        self.files = {("models", KEY): model_bytes()}
        self.reads = 0

    def get(self, bucket, key):
        self.reads += 1
        return self.files[(bucket, key)]


@pytest.fixture
def storage():
    return FakeStorage()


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
def client(storage, engine):
    with TestClient(create_app(Settings(), storage=storage, engine=engine)) as c:
        yield c
