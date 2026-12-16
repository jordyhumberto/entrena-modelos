"""Proceso consumidor: escucha `model.trained` y registra cada modelo nuevo."""
import logging
import time

import pika

from .config import Settings
from .db import init_db, make_engine, make_session_factory
from .registry import InvalidEvent, register

log = logging.getLogger("inference-consumer")

# Deben coincidir con los que declara training-service.
EVENTS_EXCHANGE = "events"
MODEL_TRAINED = "model.trained"
QUEUE = "inference.model-trained"


def consume(settings: Settings, handle) -> None:
    connection = pika.BlockingConnection(pika.URLParameters(settings.rabbitmq_url))
    channel = connection.channel()
    channel.exchange_declare(exchange=EVENTS_EXCHANGE, exchange_type="topic", durable=True)
    channel.queue_declare(queue=QUEUE, durable=True)
    channel.queue_bind(queue=QUEUE, exchange=EVENTS_EXCHANGE, routing_key=MODEL_TRAINED)
    channel.basic_qos(prefetch_count=1)

    def on_message(ch, method, properties, body):
        try:
            log.info("Modelo %s registrado", handle(body))
        except InvalidEvent as e:
            log.error("Evento inválido, se descarta: %s", e)
        except Exception:
            log.exception("Error de infraestructura; el evento vuelve a la cola")
            connection.sleep(5)
            ch.basic_nack(method.delivery_tag, requeue=True)
            return
        ch.basic_ack(method.delivery_tag)

    channel.basic_consume(queue=QUEUE, on_message_callback=on_message)
    log.info("Esperando modelos entrenados")
    channel.start_consuming()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    logging.getLogger("pika").setLevel(logging.WARNING)
    settings = Settings.from_env()
    engine = make_engine(settings.database_url)
    init_db(engine)
    Session = make_session_factory(engine)

    def handle(body: bytes) -> str:
        return register(body, Session=Session, models_bucket=settings.models_bucket)

    while True:
        try:
            consume(settings, handle)
        except pika.exceptions.AMQPError as e:
            log.warning("Se perdió RabbitMQ (%s); reintento en 5 s", type(e).__name__)
            time.sleep(5)


if __name__ == "__main__":
    main()
