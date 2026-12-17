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


def load_examples(data: bytes, delimiter: str, text_col: str, label_col: str, excluded=frozenset(),
                  edits=None):
    """Devuelve (textos, etiquetas, filas_descartadas, filas_excluidas, celdas_corregidas).

    `edits` es {fila: {columna: valor}}: se aplica por encima del CSV original.

    El número de fila cuenta los registros tras el encabezado, también los vacíos
    (la misma regla que datasets-service).
    """
    reader = csv.reader(io.StringIO(data.decode("utf-8-sig"), newline=""), delimiter=delimiter)
    header = [h.strip() for h in next(reader)]
    ti, li = header.index(text_col), header.index(label_col)
    edits = {int(k): v for k, v in (edits or {}).items()}
    texts, labels, skipped, left_out, corrected = [], [], 0, 0, 0
    for index, row in enumerate(reader):
        if not row or all(not c.strip() for c in row):
            continue
        if index in excluded:
            left_out += 1
            continue
        for column, value in edits.get(index, {}).items():
            if column in header:
                row[header.index(column)] = value
                corrected += 1
        text, label = row[ti].strip(), row[li].strip()
        if text and label:
            texts.append(text)
            labels.append(label)
        else:
            skipped += 1
    return texts, labels, skipped, left_out, corrected


def build_pipeline() -> Pipeline:
    return Pipeline([
        ("tfidf", TfidfVectorizer(ngram_range=(1, 2), strip_accents="unicode", sublinear_tf=True)),
        ("clf", LogisticRegression(max_iter=1000, class_weight="balanced")),
    ])


def prepare(data: bytes, delimiter: str, text_col: str, label_col: str, excluded=frozenset(), edits=None):
    """Carga y valida los ejemplos. Devuelve (textos, etiquetas, conteo, métricas vacías)."""
    texts, labels, skipped, left_out, corrected = load_examples(
        data, delimiter, text_col, label_col, excluded, edits)
    counts = Counter(labels)
    if len(counts) < 2:
        raise TrainingError("Se necesitan al menos 2 etiquetas distintas.")
    if len(counts) > MAX_CLASSES:
        raise TrainingError(f"Hay {len(counts)} etiquetas; el máximo es {MAX_CLASSES}. "
                            "Revisa la columna de etiqueta.")

    metrics = {"examples": len(texts), "skipped_rows": skipped, "excluded_rows": left_out,
               "edited_cells": corrected, "accuracy": None, "f1_macro": None}
    return texts, labels, counts, metrics


def holdout(texts: list[str], labels: list[str], counts: Counter):
    """Aparta ~20 % para medir, o None si hay muy pocos datos."""
    n_test = max(math.ceil(len(texts) * 0.2), len(counts))
    if min(counts.values()) < 2 or len(texts) < 10 or len(texts) - n_test < len(counts):
        return None
    return train_test_split(texts, labels, test_size=n_test, stratify=labels, random_state=42)


def score(metrics: dict, expected, predicted) -> None:
    metrics["accuracy"] = round(float(accuracy_score(expected, predicted)), 4)
    metrics["f1_macro"] = round(float(f1_score(expected, predicted, average="macro")), 4)
    metrics["test_examples"] = len(expected)


def train(data: bytes, delimiter: str, text_col: str, label_col: str, excluded=frozenset(), edits=None):
    """Entrena y devuelve (modelo serializado, etiquetas, métricas)."""
    texts, labels, counts, metrics = prepare(data, delimiter, text_col, label_col, excluded, edits)
    try:
        # Se apartan ejemplos que el modelo no ve, para medirlo con honestidad.
        split = holdout(texts, labels, counts)
        if split:
            x_tr, x_te, y_tr, y_te = split
            predicted = build_pipeline().fit(x_tr, y_tr).predict(x_te)
            score(metrics, y_te, predicted)

        model = build_pipeline().fit(texts, labels)  # el modelo final usa todos los datos
    except ValueError as e:
        raise TrainingError(f"No se pudo entrenar con estos textos: {e}") from None

    buffer = io.BytesIO()
    joblib.dump(model, buffer)
    return buffer.getvalue(), sorted(counts), metrics
