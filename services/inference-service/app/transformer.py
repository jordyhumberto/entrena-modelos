"""Carga un modelo Transformers empaquetado. Se ejecuta en CPU.

Ofrece lo mismo que un pipeline de scikit-learn (`classes_` y `predict_proba`).
"""
import io
import tarfile
import tempfile


class TransformerModel:
    def __init__(self, directory: str):
        from transformers import AutoModelForSequenceClassification, AutoTokenizer

        self._tokenizer = AutoTokenizer.from_pretrained(directory, local_files_only=True)
        self._model = AutoModelForSequenceClassification.from_pretrained(
            directory, local_files_only=True, use_safetensors=True).eval()
        labels = self._model.config.id2label
        self.classes_ = [labels[i] for i in range(len(labels))]

    def predict_proba(self, texts: list[str]) -> list[list[float]]:
        import torch

        encoded = self._tokenizer(texts, padding=True, truncation=True, max_length=128,
                                  return_tensors="pt")
        with torch.no_grad():
            return self._model(**encoded).logits.softmax(-1).tolist()


def unpack(data: bytes, directory: str) -> None:
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
        tar.extractall(directory, filter="data")  # rechaza rutas fuera de la carpeta


def load_transformer(data: bytes) -> TransformerModel:
    with tempfile.TemporaryDirectory() as directory:
        unpack(data, directory)
        return TransformerModel(directory)
