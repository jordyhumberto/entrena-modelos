"""Proceso worker: consume la cola y entrena. Se pueden levantar varias copias."""
import json
import logging
import threading
import time

import pika

from .broker import RabbitBroker, declare_topology
from .config import Settings
from .db import init_db, make_engine, make_session_factory
from .processing import process_job
from .storage import S3Storage

log = logging.getLogger("training-worker")


def consume(settings: Settings, handle) -> None:
    connection = pika.BlockingConnection(pika.URLParameters(settings.rabbitmq_url))
    channel = connection.channel()
    declare_topology(channel)
    channel.basic_qos(prefetch_count=1)  # un trabajo a la vez: se reparten entre workers

    def on_message(ch, method, properties, body):
        def work():
            try:
                job_id = json.loads(body)["job_id"]
                log.info("Entrenamiento %s recibido", job_id)
                handle(job_id, method.redelivered)
                log.info("Entrenamiento %s procesado", job_id)
                done = lambda: ch.basic_ack(method.delivery_tag)
            except (ValueError, KeyError, TypeError):
                log.error("Mensaje inválido, se descarta: %r", body)
                done = lambda: ch.basic_ack(method.delivery_tag)
            except Exception:
                log.exception("Error de infraestructura; el mensaje vuelve a la cola")
                time.sleep(5)
                done = lambda: ch.basic_nack(method.delivery_tag, requeue=True)
            connection.add_callback_threadsafe(done)

        # En un hilo aparte: así la conexión sigue viva aunque el entrenamiento sea largo.
        threading.Thread(target=work, daemon=True).start()

    channel.basic_consume(queue=settings.worker_queue, on_message_callback=on_message)
    log.info("Worker esperando trabajos en %s", settings.worker_queue)
    channel.start_consuming()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    logging.getLogger("pika").setLevel(logging.WARNING)
    settings = Settings.from_env()
    engine = make_engine(settings.database_url)
    init_db(engine)
    Session = make_session_factory(engine)
    storage = S3Storage(settings)
    storage.ensure_bucket(settings.models_bucket)
    broker = RabbitBroker(settings.rabbitmq_url)

    def handle(job_id: str, redelivered: bool) -> None:
        process_job(job_id, Session=Session, storage=storage, broker=broker,
                    models_bucket=settings.models_bucket, redelivered=redelivered)

    while True:
        try:
            consume(settings, handle)
        except pika.exceptions.AMQPError as e:
            log.warning("Se perdió RabbitMQ (%s); reintento en 5 s", type(e).__name__)
            time.sleep(5)


if __name__ == "__main__":
    main()
