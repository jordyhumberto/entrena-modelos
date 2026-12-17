"""Fine-tuning de un modelo Transformers, en GPU si existe y en CPU si no.

torch y transformers se importan dentro de las funciones: la API y el worker
clásico no los necesitan instalados.
"""
import io
import os
import tarfile
import tempfile
from pathlib import Path

from .training import TrainingError, holdout, prepare, score

BASE_MODEL = "distilbert-base-multilingual-cased"


def resolve_device(requested: str, cuda_available: bool) -> str:
    """Traduce lo que pidió el usuario a un dispositivo de torch."""
    if requested == "cpu":
        return "cpu"
    if requested == "gpu" and not cuda_available:
        raise TrainingError("Se pidió GPU, pero este worker no tiene ninguna disponible.")
    return "cuda" if cuda_available else "cpu"


def _fit(texts, labels, classes, device):
    """Entrena desde el modelo base y devuelve (modelo, tokenizador)."""
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    base = os.getenv("BASE_MODEL", BASE_MODEL)
    epochs = int(os.getenv("TRAIN_EPOCHS", "4"))
    batch = int(os.getenv("TRAIN_BATCH_SIZE", "16"))
    torch.manual_seed(42)
    try:
        tokenizer = AutoTokenizer.from_pretrained(base)
        model = AutoModelForSequenceClassification.from_pretrained(
            base, num_labels=len(classes),
            id2label=dict(enumerate(classes)), label2id={c: i for i, c in enumerate(classes)},
        ).to(device)
    except OSError as e:
        raise TrainingError(f"No se pudo obtener el modelo base '{base}': {e}") from None

    targets = torch.tensor([classes.index(label) for label in labels])
    # Las etiquetas con pocos ejemplos pesan más, igual que en el algoritmo clásico.
    counts = torch.bincount(targets, minlength=len(classes)).float()
    loss_fn = torch.nn.CrossEntropyLoss(weight=(len(targets) / (len(classes) * counts)).to(device))
    optimizer = torch.optim.AdamW(model.parameters(), lr=5e-5)

    model.train()
    for _ in range(epochs):
        for chunk in torch.randperm(len(texts)).split(batch):
            encoded = tokenizer([texts[i] for i in chunk], padding=True, truncation=True,
                                max_length=128, return_tensors="pt").to(device)
            optimizer.zero_grad()
            loss_fn(model(**encoded).logits, targets[chunk].to(device)).backward()
            optimizer.step()
    model.eval()
    return model, tokenizer


def _predict(model, tokenizer, texts, device) -> list[str]:
    import torch

    result = []
    with torch.no_grad():
        for start in range(0, len(texts), 32):
            encoded = tokenizer(texts[start:start + 32], padding=True, truncation=True,
                                max_length=128, return_tensors="pt").to(device)
            result += [model.config.id2label[i] for i in model(**encoded).logits.argmax(-1).tolist()]
    return result


def pack(directory: str) -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz", compresslevel=1) as tar:
        for path in sorted(Path(directory).iterdir()):
            tar.add(path, arcname=path.name)
    return buffer.getvalue()


def train_transformer(data: bytes, delimiter: str, text_col: str, label_col: str, device: str,
                      excluded=frozenset(), edits=None):
    """Entrena y devuelve (modelo empaquetado, etiquetas, métricas)."""
    texts, labels, counts, metrics = prepare(data, delimiter, text_col, label_col, excluded, edits)
    import torch

    device = resolve_device(device, torch.cuda.is_available())
    classes = sorted(counts)
    metrics["device"] = device
    try:
        split = holdout(texts, labels, counts)
        if split:
            x_tr, x_te, y_tr, y_te = split
            model, tokenizer = _fit(x_tr, y_tr, classes, device)
            score(metrics, y_te, _predict(model, tokenizer, x_te, device))
            del model
        model, tokenizer = _fit(texts, labels, classes, device)  # el final usa todos los datos
        with tempfile.TemporaryDirectory() as directory:
            model.save_pretrained(directory)  # safetensors: cargarlo no ejecuta código
            tokenizer.save_pretrained(directory)
            packed = pack(directory)
    except torch.cuda.OutOfMemoryError:
        raise TrainingError("La GPU se quedó sin memoria. Prueba con CPU o con menos datos.") from None
    finally:
        if device == "cuda":
            torch.cuda.empty_cache()
    return packed, classes, metrics
