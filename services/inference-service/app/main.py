"""API de inferencia: lista los modelos y clasifica textos."""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from sqlalchemy import select
from sqlalchemy.engine import Engine

from .config import Settings
from .db import Model, init_db, make_engine, make_session_factory
from .predictor import Predictor
from .schemas import ModelOut, Prediction, PredictRequest
from .storage import S3Storage, Storage

log = logging.getLogger("inference-api")


def create_app(
    settings: Settings | None = None,
    storage: Storage | None = None,
    engine: Engine | None = None,
) -> FastAPI:
    settings = settings or Settings.from_env()
    predictor = Predictor(storage or S3Storage(settings), settings.model_cache_size)
    engine = engine or make_engine(settings.database_url)
    Session = make_session_factory(engine)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        init_db(engine)
        yield

    app = FastAPI(title="inference-service", lifespan=lifespan)

    def find(model_id: str) -> Model:
        with Session() as db:
            model = db.get(Model, model_id)
        if model is None:
            raise HTTPException(404, "Modelo no encontrado")
        return model

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok"}

    @app.get("/models", response_model=list[ModelOut])
    def list_models(limit: int = 50, offset: int = 0) -> list[Model]:
        limit = max(1, min(limit, 200))
        with Session() as db:
            q = select(Model).order_by(Model.created_at.desc()).limit(limit).offset(max(offset, 0))
            return list(db.scalars(q))

    @app.get("/models/{model_id}", response_model=ModelOut)
    def get_model(model_id: str) -> Model:
        return find(model_id)

    @app.post("/models/{model_id}/predict", response_model=Prediction)
    def predict(model_id: str, body: PredictRequest) -> dict:
        model = find(model_id)
        if not body.text.strip():
            raise HTTPException(422, "Escribe un texto para clasificar")
        try:
            scores = predictor.predict(model, body.text)
        except Exception:
            log.exception("No se pudo usar el modelo %s", model_id)
            raise HTTPException(503, "El modelo no se pudo cargar") from None
        label, confidence = scores[0]
        return {
            "model_id": model.id,
            "label": label,
            "confidence": confidence,
            "scores": [{"label": name, "score": score} for name, score in scores],
        }

    return app


app = create_app()
