"""Carga modelos bajo demanda y guarda en memoria los usados más recientemente."""
import io
import threading
from collections import OrderedDict

import joblib

from .db import Model
from .storage import Storage
from .transformer import load_transformer


def load_joblib(data: bytes):
    return joblib.load(io.BytesIO(data))


class Predictor:
    def __init__(self, storage: Storage, cache_size: int = 5):
        self._storage = storage
        self._size = max(1, cache_size)
        self._cache: OrderedDict[str, object] = OrderedDict()
        self._lock = threading.Lock()

    def _load(self, model: Model):
        # La clave del archivo cambia si el modelo cambia, así que sirve de clave de caché.
        with self._lock:
            if model.key in self._cache:
                self._cache.move_to_end(model.key)
                return self._cache[model.key]
        data = self._storage.get(model.bucket, model.key)
        loader = load_transformer if model.algorithm == "transformer" else load_joblib
        loaded = loader(data)
        with self._lock:
            self._cache[model.key] = loaded
            while len(self._cache) > self._size:
                self._cache.popitem(last=False)
        return loaded

    def predict_many(self, model: Model, texts: list[str], batch_size: int = 32) -> list[tuple[str, float]]:
        """Devuelve (etiqueta, probabilidad) de la mejor opción para cada texto, en el mismo orden."""
        pipeline = self._load(model)
        result = []
        for start in range(0, len(texts), batch_size):  # por tandas, para no llenar la memoria
            for row in pipeline.predict_proba(texts[start:start + batch_size]):
                best = max(range(len(row)), key=lambda i: row[i])
                result.append((str(pipeline.classes_[best]), float(row[best])))
        return result

    def predict(self, model: Model, text: str) -> list[tuple[str, float]]:
        """Devuelve (etiqueta, probabilidad) de mayor a menor."""
        pipeline = self._load(model)
        probabilities = pipeline.predict_proba([text])[0]
        pairs = [(str(label), round(float(p), 4)) for label, p in zip(pipeline.classes_, probabilities)]
        return sorted(pairs, key=lambda pair: pair[1], reverse=True)
