from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ModelTrained(BaseModel):
    """Evento `model.trained` que publica training-service."""

    model_config = ConfigDict(protected_namespaces=())

    model_id: str = Field(min_length=1, max_length=36)
    bucket: str
    key: str = Field(max_length=300)
    labels: list[str]
    algorithm: str = Field(max_length=30)
    metrics: dict | None = None


class ModelOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    labels: list[str]
    algorithm: str
    metrics: dict | None
    created_at: datetime


class PredictRequest(BaseModel):
    text: str = Field(min_length=1, max_length=10_000)


class LabelScore(BaseModel):
    label: str
    score: float


class Prediction(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    model_id: str
    label: str
    confidence: float
    scores: list[LabelScore]
