"""Mensajería detrás de una interfaz (RabbitMQ hoy; Amazon MQ o SQS después)."""
import json
from typing import Protocol

import pika

JOBS_QUEUE = "training.jobs"
# Cola aparte: solo la consumen los workers que tienen PyTorch (y quizá GPU).
TRANSFORMER_QUEUE = "training.jobs.transformers"
EVENTS_EXCHANGE = "events"
MODEL_TRAINED = "model.trained"
# Se declara aquí para que los eventos no se pierdan antes de que exista inference-service.
MODEL_TRAINED_QUEUE = "inference.model-trained"


class Broker(Protocol):
    def publish_job(self, job_id: str, algorithm: str) -> None: ...
    def publish_model_trained(self, event: dict) -> None: ...


def declare_topology(channel) -> None:
    channel.queue_declare(queue=JOBS_QUEUE, durable=True)
    channel.queue_declare(queue=TRANSFORMER_QUEUE, durable=True)
    channel.exchange_declare(exchange=EVENTS_EXCHANGE, exchange_type="topic", durable=True)
    channel.queue_declare(queue=MODEL_TRAINED_QUEUE, durable=True)
    channel.queue_bind(queue=MODEL_TRAINED_QUEUE, exchange=EVENTS_EXCHANGE, routing_key=MODEL_TRAINED)


def queue_for(algorithm: str) -> str:
    return TRANSFORMER_QUEUE if algorithm == "transformer" else JOBS_QUEUE


class RabbitBroker:
    """Abre una conexión por publicación: simple y seguro entre hilos."""

    def __init__(self, url: str):
        self._url = url

    def _publish(self, exchange: str, routing_key: str, body: dict) -> None:
        connection = pika.BlockingConnection(pika.URLParameters(self._url))
        try:
            channel = connection.channel()
            declare_topology(channel)
            channel.confirm_delivery()  # RabbitMQ confirma que recibió el mensaje
            channel.basic_publish(
                exchange=exchange,
                routing_key=routing_key,
                body=json.dumps(body).encode(),
                properties=pika.BasicProperties(delivery_mode=2, content_type="application/json"),
                mandatory=True,
            )
        finally:
            connection.close()

    def publish_job(self, job_id: str, algorithm: str) -> None:
        self._publish("", queue_for(algorithm), {"job_id": job_id})

    def publish_model_trained(self, event: dict) -> None:
        self._publish(EVENTS_EXCHANGE, MODEL_TRAINED, event)
