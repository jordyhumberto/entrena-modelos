import pytest

from app.db import Model
from app.registry import InvalidEvent, register
from conftest import MODEL_ID, event


def test_registers_model(Session):
    assert register(event(), Session=Session, models_bucket="models") == MODEL_ID
    with Session() as db:
        assert db.get(Model, MODEL_ID).labels == ["despedida", "saludo"]


def test_repeated_event_does_not_duplicate(Session):
    register(event(), Session=Session, models_bucket="models")
    register(event(), Session=Session, models_bucket="models")
    with Session() as db:
        assert db.query(Model).count() == 1


@pytest.mark.parametrize("body", [
    b"no es json",
    b"[]",
    b'{"model_id": "x"}',
    event(bucket="datasets"),
    event(key="models/otro-id/t.joblib"),
])
def test_rejects_bad_events(Session, body):
    with pytest.raises(InvalidEvent):
        register(body, Session=Session, models_bucket="models")
    with Session() as db:
        assert db.query(Model).count() == 0
