"""Entrenamiento clásico en CPU: TF-IDF + regresión logística."""
import csv
import io
import math
from collections import Counter

import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline

MAX_CLASSES = 100


class TrainingError(ValueError):
    """Los datos no permiten entrenar. El mensaje es para el usuario."""


def load_examples(data: bytes, delimiter: str, text_col: str, label_col: str):
    """Devuelve (textos, etiquetas, filas_descartadas)."""
    reader = csv.reader(io.StringIO(data.decode("utf-8-sig"), newline=""), delimiter=delimiter)
    header = [h.strip() for h in next(reader)]
    ti, li = header.index(text_col), header.index(label_col)
    texts, labels, skipped = [], [], 0
    for row in reader:
        if not row or all(not c.strip() for c in row):
            continue
        text, label = row[ti].strip(), row[li].strip()
        if text and label:
            texts.append(text)
            labels.append(label)
        else:
            skipped += 1
    return texts, labels, skipped


def build_pipeline() -> Pipeline:
    return Pipeline([
        ("tfidf", TfidfVectorizer(ngram_range=(1, 2), strip_accents="unicode", sublinear_tf=True)),
        ("clf", LogisticRegression(max_iter=1000, class_weight="balanced")),
    ])


def train(data: bytes, delimiter: str, text_col: str, label_col: str):
    """Entrena y devuelve (modelo serializado, etiquetas, métricas)."""
    texts, labels, skipped = load_examples(data, delimiter, text_col, label_col)
    counts = Counter(labels)
    if len(counts) < 2:
        raise TrainingError("Se necesitan al menos 2 etiquetas distintas.")
    if len(counts) > MAX_CLASSES:
        raise TrainingError(f"Hay {len(counts)} etiquetas; el máximo es {MAX_CLASSES}. "
                            "Revisa la columna de etiqueta.")

    metrics = {"examples": len(texts), "skipped_rows": skipped, "accuracy": None, "f1_macro": None}
    n_test = max(math.ceil(len(texts) * 0.2), len(counts))
    try:
        # Se apartan ejemplos que el modelo no ve, para medirlo con honestidad.
        if min(counts.values()) >= 2 and len(texts) >= 10 and len(texts) - n_test >= len(counts):
            x_tr, x_te, y_tr, y_te = train_test_split(
                texts, labels, test_size=n_test, stratify=labels, random_state=42
            )
            predicted = build_pipeline().fit(x_tr, y_tr).predict(x_te)
            metrics["accuracy"] = round(float(accuracy_score(y_te, predicted)), 4)
            metrics["f1_macro"] = round(float(f1_score(y_te, predicted, average="macro")), 4)
            metrics["test_examples"] = len(y_te)

        model = build_pipeline().fit(texts, labels)  # el modelo final usa todos los datos
    except ValueError as e:
        raise TrainingError(f"No se pudo entrenar con estos textos: {e}") from None

    buffer = io.BytesIO()
    joblib.dump(model, buffer)
    return buffer.getvalue(), sorted(counts), metrics
