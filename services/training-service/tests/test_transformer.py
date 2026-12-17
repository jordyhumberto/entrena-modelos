import pytest
from test_processing import get, new_job, run

from app import processing
from app.broker import JOBS_QUEUE, TRANSFORMER_QUEUE, queue_for
from app.training import TrainingError
from app.transformer import resolve_device
from conftest import DATASET_ID


def test_elige_dispositivo():
    assert resolve_device("auto", True) == "cuda"
    assert resolve_device("auto", False) == "cpu"
    assert resolve_device("cpu", True) == "cpu"
    assert resolve_device("gpu", True) == "cuda"
    with pytest.raises(TrainingError):
        resolve_device("gpu", False)


def test_cada_algoritmo_va_a_su_cola():
    assert queue_for("logreg") == JOBS_QUEUE
    assert queue_for("transformer") == TRANSFORMER_QUEUE


def test_la_api_acepta_gpu_para_transformer(client):
    body = {"dataset_id": DATASET_ID, "text_column": "texto", "label_column": "categoria",
            "algorithm": "transformer", "device": "gpu"}
    r = client.post("/jobs", json=body)
    assert r.status_code == 201 and r.json()["device"] == "gpu"


def test_el_worker_guarda_el_modelo_empaquetado(Session, storage, broker, monkeypatch):
    monkeypatch.setattr(processing, "train_transformer",
                        lambda *args: (b"paquete", ["a", "b"], {"device": "cuda"}))
    job_id = new_job(Session, algorithm="transformer", device="auto")
    run(job_id, Session, storage, broker)
    job = get(Session, job_id)
    assert job.status == "done" and job.model_key.endswith(".tar.gz")
    assert broker.events[0]["algorithm"] == "transformer"
