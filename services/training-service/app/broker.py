"""Mensajería detrás de una interfaz (RabbitMQ hoy; Amazon MQ o SQS después)."""
import json
from typing import Protocol

import pika

JOBS_QUEUE = "training.jobs"
EVENTS_EXCHANGE = "events"
MODEL_TRAINED = "model.trained"
# Se declara aquí para que los eventos no se pierdan antes de que exista inference-service.
MODEL_TRAINED_QUEUE = "inference.model-trained"


class Broker(Protocol):
    def publish_job(self, job_id: str) -> None: ...
    def publish_model_trained(self, event: dict) -> None: ...


def declare_topology(channel) -> None:
    channel.queue_declare(queue=JOBS_QUEUE, durable=True)
    channel.exchange_declare(exchange=EVENTS_EXCHANGE, exchange_type="topic", durable=True)
    channel.queue_declare(queue=MODEL_TRAINED_QUEUE, durable=True)
    channel.queue_bind(queue=MODEL_TRAINED_QUEUE, exchange=EVENTS_EXCHANGE, routing_key=MODEL_TRAINED)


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

    def publish_job(self, job_id: str) -> None:
        self._publish("", JOBS_QUEUE, {"job_id": job_id})

    def publish_model_trained(self, event: dict) -> None:
        self._publish(EVENTS_EXCHANGE, MODEL_TRAINED, event)
