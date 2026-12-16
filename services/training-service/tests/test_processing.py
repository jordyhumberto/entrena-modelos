import io

import joblib
import pytest
from conftest import CSV

from app.db import Job
from app.processing import claim, process_job
from app.training import TrainingError, train


def new_job(Session, **kw):
    values = dict(dataset_id="d", dataset_bucket="datasets", dataset_key="d.csv", delimiter=",",
                  text_column="texto", label_column="categoria", algorithm="logreg", device="cpu")
    job = Job(**{**values, **kw})
    with Session() as db:
        db.add(job)
        db.commit()
    return job.id


def run(job_id, Session, storage, broker, **kw):
    process_job(job_id, Session=Session, storage=storage, broker=broker, models_bucket="models", **kw)


def get(Session, job_id):
    with Session() as db:
        return db.get(Job, job_id)


def test_entrena_guarda_y_avisa(Session, storage, broker):
    job_id = new_job(Session)
    run(job_id, Session, storage, broker)
    job = get(Session, job_id)
    assert job.status == "done" and job.labels == ["despedida", "saludo"]
    assert job.metrics["examples"] == 16 and 0 <= job.metrics["accuracy"] <= 1
    model = joblib.load(io.BytesIO(storage.files[("models", job.model_key)]))
    assert list(model.predict(["hola buenos dias"])) == ["saludo"]
    assert [e["model_id"] for e in broker.events] == [job_id]


def test_mensaje_repetido_no_reentrena(Session, storage, broker):
    job_id = new_job(Session)
    run(job_id, Session, storage, broker)
    key = get(Session, job_id).model_key
    run(job_id, Session, storage, broker)
    assert get(Session, job_id).model_key == key and len(broker.events) == 1


def test_reentrega_de_trabajo_terminado_reenvia_el_aviso(Session, storage, broker):
    job_id = new_job(Session)
    run(job_id, Session, storage, broker)
    run(job_id, Session, storage, broker, redelivered=True)
    assert len(broker.events) == 2


def test_solo_un_worker_toma_el_trabajo(Session):
    job_id = new_job(Session)
    assert claim(Session, job_id, False)
    assert claim(Session, job_id, False) is None


def test_reentrega_retoma_un_trabajo_abandonado(Session, storage, broker):
    job_id = new_job(Session)
    claim(Session, job_id, False)  # un worker lo tomó y murió
    run(job_id, Session, storage, broker, redelivered=True)
    assert get(Session, job_id).status == "done"


def test_datos_insuficientes_falla_con_mensaje(Session, storage, broker):
    storage.files[("datasets", "d.csv")] = b"texto,categoria\nhola,a\nbuenas,a\n"
    job_id = new_job(Session)
    run(job_id, Session, storage, broker)
    job = get(Session, job_id)
    assert job.status == "failed" and "2 etiquetas" in job.error and not broker.events


def test_error_inesperado_falla_sin_reventar(Session, storage, broker):
    job_id = new_job(Session, dataset_key="no-existe.csv")
    run(job_id, Session, storage, broker)
    assert get(Session, job_id).status == "failed"


def test_pocos_datos_entrena_sin_metricas():
    _, labels, metrics = train(b"texto;tipo\nhola;a\nadios;b\n;a\n", ";", "texto", "tipo")
    assert labels == ["a", "b"] and metrics["accuracy"] is None and metrics["skipped_rows"] == 1


def test_textos_sin_palabras():
    with pytest.raises(TrainingError):
        train(b"texto,tipo\n!,a\n?,b\n", ",", "texto", "tipo")


def test_csv_de_ejemplo_es_determinista():
    a = train(CSV, ",", "texto", "categoria")[2]
    assert a == train(CSV, ",", "texto", "categoria")[2]
