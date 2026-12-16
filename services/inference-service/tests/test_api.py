from app.predictor import Predictor
from app.registry import register
from conftest import MODEL_ID, event


def add_model(Session):
    register(event(), Session=Session, models_bucket="models")


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_list_and_get(client, Session):
    assert client.get("/models").json() == []
    add_model(Session)
    assert [m["id"] for m in client.get("/models").json()] == [MODEL_ID]
    assert client.get(f"/models/{MODEL_ID}").json()["metrics"] == {"accuracy": 0.9}


def test_predict(client, Session):
    add_model(Session)
    r = client.post(f"/models/{MODEL_ID}/predict", json={"text": "hola buenos dias"})
    assert r.status_code == 200
    body = r.json()
    assert body["label"] == "saludo"
    assert body["confidence"] == body["scores"][0]["score"] > 0.5
    assert abs(sum(s["score"] for s in body["scores"]) - 1) < 0.01


def test_model_is_loaded_once(client, Session, storage):
    add_model(Session)
    for _ in range(3):
        client.post(f"/models/{MODEL_ID}/predict", json={"text": "chao"})
    assert storage.reads == 1


def test_cache_drops_the_oldest(storage):
    from app.db import Model

    content = next(iter(storage.files.values()))
    storage.files[("models", "b")] = content
    storage.files[("models", "c")] = content
    predictor = Predictor(storage, cache_size=2)
    for key in [next(iter(storage.files))[1], "b", "c", "b"]:
        predictor.predict(Model(bucket="models", key=key), "hola")
    assert storage.reads == 3
    assert len(predictor._cache) == 2


def test_unknown_model(client):
    assert client.get("/models/nada").status_code == 404
    assert client.post("/models/nada/predict", json={"text": "hola"}).status_code == 404


def test_empty_text(client, Session):
    add_model(Session)
    for text in ["", "   "]:
        r = client.post(f"/models/{MODEL_ID}/predict", json={"text": text})
        assert r.status_code == 422


def test_missing_file(client, Session, storage):
    add_model(Session)
    storage.files.clear()
    r = client.post(f"/models/{MODEL_ID}/predict", json={"text": "hola"})
    assert r.status_code == 503
