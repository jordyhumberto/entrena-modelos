"""Registra en el catálogo los modelos anunciados. Repetir un evento no rompe nada."""
import json
import logging

from pydantic import ValidationError
from sqlalchemy.orm import sessionmaker

from .db import Model
from .schemas import ModelTrained

log = logging.getLogger("inference-registry")


class InvalidEvent(ValueError):
    """El mensaje nunca se podrá procesar: se descarta en vez de reintentarlo."""


def register(body: bytes, *, Session: sessionmaker, models_bucket: str) -> str:
    try:
        event = ModelTrained.model_validate(json.loads(body))
    except (ValueError, ValidationError) as e:
        raise InvalidEvent(str(e)) from None

    # Cargar un modelo joblib ejecuta código: solo se aceptan archivos de nuestro
    # propio bucket y de la carpeta de ese modelo.
    if event.bucket != models_bucket or not event.key.startswith(f"models/{event.model_id}/"):
        raise InvalidEvent(f"Ubicación de modelo no permitida: {event.bucket}/{event.key}")

    with Session() as db:
        # merge = insertar o actualizar, así un evento repetido no duplica.
        db.merge(Model(
            id=event.model_id, bucket=event.bucket, key=event.key, labels=event.labels,
            algorithm=event.algorithm, metrics=event.metrics,
        ))
        db.commit()
    return event.model_id
