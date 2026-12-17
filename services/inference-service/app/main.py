"""API de inferencia: lista los modelos y clasifica textos."""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, File, Form, HTTPException, Response, UploadFile
from sqlalchemy import select
from sqlalchemy.engine import Engine

from .batch import BatchError, TooManyRows, classify_csv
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

    @app.post("/models/{model_id}/predict-file")
    def predict_file(model_id: str, file: UploadFile = File(...), text_column: str | None = Form(None),
                     label_column: str | None = Form(None)) -> Response:
        """Recibe un CSV con textos y lo devuelve con la etiqueta y la confianza de cada fila."""
        model = find(model_id)
        if not (file.filename or "").lower().endswith(".csv"):
            raise HTTPException(422, "El archivo debe ser un .csv. Si es un Excel, guárdalo como CSV UTF-8.")
        limit = settings.max_batch_mb * 1024 * 1024
        data = file.file.read(limit + 1)
        if len(data) > limit:
            raise HTTPException(413, f"El archivo supera el máximo de {settings.max_batch_mb} MB")
        try:
            content, summary = classify_csv(data, predictor, model, text_column=text_column or None,
                                            label_column=label_column or None, max_rows=settings.max_batch_rows)
        except TooManyRows as e:
            raise HTTPException(413, str(e)) from None
        except BatchError as e:
            raise HTTPException(422, str(e)) from None
        except Exception:
            log.exception("No se pudo clasificar el archivo con el modelo %s", model_id)
            raise HTTPException(503, "El modelo no se pudo usar") from None
        return Response(content, media_type="text/csv; charset=utf-8", headers={
            "X-Rows-Classified": str(summary.classified), "X-Rows-Blank": str(summary.blank),
            "X-Rows-Kept": str(summary.kept), "X-Column-Created": str(summary.created_column).lower(),
        })

    return app


app = create_app()
