"""API de entrenamientos: registra el trabajo y lo encola. No entrena nada."""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from sqlalchemy import select
from sqlalchemy.engine import Engine

from .broker import Broker, RabbitBroker
from .config import Settings
from .datasets_client import DatasetsClient, DatasetsUnavailable
from .db import FAILED, Job, init_db, make_engine, make_session_factory, now
from .schemas import JobCreate, JobOut

log = logging.getLogger("training-api")


def create_app(
    settings: Settings | None = None,
    broker: Broker | None = None,
    datasets: DatasetsClient | None = None,
    engine: Engine | None = None,
) -> FastAPI:
    settings = settings or Settings.from_env()
    broker = broker or RabbitBroker(settings.rabbitmq_url)
    datasets = datasets or DatasetsClient(settings.datasets_url)
    engine = engine or make_engine(settings.database_url)
    Session = make_session_factory(engine)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        init_db(engine)
        yield

    app = FastAPI(title="training-service", lifespan=lifespan)

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok"}

    @app.post("/jobs", response_model=JobOut, status_code=201)
    def create_job(body: JobCreate) -> Job:
        if body.algorithm == "logreg" and body.device == "gpu":
            raise HTTPException(422, "El algoritmo clásico (logreg) solo usa CPU")
        try:
            dataset = datasets.get(str(body.dataset_id))
        except DatasetsUnavailable:
            raise HTTPException(503, "datasets-service no está disponible") from None
        if dataset is None:
            raise HTTPException(404, "Dataset no encontrado")

        columns = [c["name"] for c in dataset["columns"]]
        for col in (body.text_column, body.label_column):
            if col not in columns:
                raise HTTPException(422, f"La columna '{col}' no existe. Disponibles: {columns}")
        if body.text_column == body.label_column:
            raise HTTPException(422, "La columna de texto y la de etiqueta deben ser distintas")

        job = Job(
            dataset_id=str(body.dataset_id),
            dataset_bucket=dataset["storage_bucket"],
            dataset_key=dataset["storage_key"],
            delimiter=dataset["delimiter"],
            text_column=body.text_column,
            label_column=body.label_column,
            excluded_rows=sorted(dataset.get("excluded_rows") or []),
            edits=dataset.get("edits") or None,
            algorithm=body.algorithm,
            device="cpu" if body.algorithm == "logreg" else body.device,
        )
        with Session() as db:
            db.add(job)
            db.commit()
        try:
            broker.publish_job(job.id, job.algorithm)
        except Exception:
            log.exception("No se pudo encolar el trabajo %s", job.id)
            with Session() as db:
                stored = db.get(Job, job.id)
                stored.status, stored.error = FAILED, "No se pudo encolar el entrenamiento"
                stored.finished_at = now()
                db.commit()
            raise HTTPException(503, "La cola de trabajos no está disponible") from None
        return job

    @app.get("/jobs", response_model=list[JobOut])
    def list_jobs(limit: int = 50, offset: int = 0) -> list[Job]:
        limit = max(1, min(limit, 200))
        with Session() as db:
            q = select(Job).order_by(Job.created_at.desc()).limit(limit).offset(max(offset, 0))
            return list(db.scalars(q))

    @app.get("/jobs/{job_id}", response_model=JobOut)
    def get_job(job_id: str) -> Job:
        with Session() as db:
            job = db.get(Job, job_id)
        if job is None:
            raise HTTPException(404, "Entrenamiento no encontrado")
        return job

    return app


app = create_app()
