import pytest
from conftest import DATASET_ID

BODY = {"dataset_id": DATASET_ID, "text_column": "texto", "label_column": "categoria"}


def test_crear_trabajo_queda_en_cola(client, broker):
    r = client.post("/jobs", json=BODY)
    assert r.status_code == 201
    job = r.json()
    assert job["status"] == "queued" and job["device"] == "cpu" and job["algorithm"] == "logreg"
    assert broker.jobs == [job["id"]]
    assert client.get(f"/jobs/{job['id']}").json()["status"] == "queued"
    assert [j["id"] for j in client.get("/jobs").json()] == [job["id"]]


@pytest.mark.parametrize("cambio,codigo", [
    ({"dataset_id": "22222222-2222-2222-2222-222222222222"}, 404),
    ({"dataset_id": "../health"}, 422),
    ({"text_column": "no_existe"}, 422),
    ({"label_column": "texto"}, 422),
    ({"device": "gpu"}, 422),
    ({"algorithm": "magia"}, 422),
])
def test_peticiones_invalidas(client, broker, cambio, codigo):
    assert client.post("/jobs", json={**BODY, **cambio}).status_code == codigo
    assert broker.jobs == []


def test_datasets_caido(client, datasets):
    datasets.down = True
    assert client.post("/jobs", json=BODY).status_code == 503


def test_cola_caida_marca_el_trabajo_como_fallido(client, broker):
    broker.broken = True
    assert client.post("/jobs", json=BODY).status_code == 503
    assert client.get("/jobs").json()[0]["status"] == "failed"


def test_trabajo_inexistente(client):
    assert client.get("/jobs/nada").status_code == 404
