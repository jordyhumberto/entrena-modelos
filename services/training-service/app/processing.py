"""Ejecuta un trabajo de la cola. Procesar dos veces el mismo mensaje no rompe nada."""
import logging
import uuid

from sqlalchemy import or_, update
from sqlalchemy.orm import sessionmaker

from .broker import Broker
from .db import DONE, FAILED, QUEUED, RUNNING, Job, now
from .storage import Storage
from .training import TrainingError, train
from .transformer import train_transformer

log = logging.getLogger("training-worker")


def claim(Session: sessionmaker, job_id: str, redelivered: bool) -> str | None:
    """Toma el trabajo de forma atómica. Devuelve el token, o None si no hay que hacerlo.

    Un mensaje reentregado significa que el worker anterior perdió la conexión,
    así que un trabajo 'running' se puede retomar.
    """
    token = str(uuid.uuid4())
    takeable = Job.status == QUEUED
    if redelivered:
        takeable = or_(takeable, Job.status == RUNNING)
    with Session() as db:
        result = db.execute(
            update(Job).where(Job.id == job_id, takeable)
            .values(status=RUNNING, worker_token=token, started_at=now())
        )
        db.commit()
    return token if result.rowcount == 1 else None


def _finish(Session: sessionmaker, job_id: str, token: str, **values) -> bool:
    """Escribe el resultado solo si este worker sigue siendo el dueño del trabajo."""
    with Session() as db:
        result = db.execute(
            update(Job).where(Job.id == job_id, Job.worker_token == token, Job.status == RUNNING)
            .values(finished_at=now(), **values)
        )
        db.commit()
    return result.rowcount == 1


def _announce(Session: sessionmaker, broker: Broker, job_id: str) -> None:
    with Session() as db:
        job = db.get(Job, job_id)
    if job is None or job.status != DONE:
        return
    broker.publish_model_trained({
        "model_id": job.id,
        "bucket": job.model_bucket,
        "key": job.model_key,
        "labels": job.labels,
        "algorithm": job.algorithm,
        "metrics": job.metrics,
    })


def process_job(
    job_id: str,
    *,
    Session: sessionmaker,
    storage: Storage,
    broker: Broker,
    models_bucket: str,
    redelivered: bool = False,
) -> None:
    token = claim(Session, job_id, redelivered)
    if token is None:
        # Ya terminado o de otro worker. Si terminó pero no se avisó, se avisa ahora.
        if redelivered:
            _announce(Session, broker, job_id)
        return

    with Session() as db:
        job = db.get(Job, job_id)
    try:
        data = storage.get(job.dataset_bucket, job.dataset_key)
        excluded = frozenset(job.excluded_rows or [])
        if job.algorithm == "transformer":
            model, labels, metrics = train_transformer(
                data, job.delimiter, job.text_column, job.label_column, job.device, excluded, job.edits)
            extension = "tar.gz"
        else:
            model, labels, metrics = train(data, job.delimiter, job.text_column, job.label_column, excluded, job.edits)
            extension = "joblib"
        key = f"models/{job.id}/{token}.{extension}"
        storage.put(models_bucket, key, model)
    except TrainingError as e:
        _finish(Session, job_id, token, status=FAILED, error=str(e))
        return
    except Exception:
        log.exception("Falló el entrenamiento %s", job_id)
        _finish(Session, job_id, token, status=FAILED,
                error="Error interno al entrenar. Revisa los registros del worker.")
        return

    if _finish(Session, job_id, token, status=DONE, labels=labels, metrics=metrics,
               model_bucket=models_bucket, model_key=key):
        _announce(Session, broker, job_id)
