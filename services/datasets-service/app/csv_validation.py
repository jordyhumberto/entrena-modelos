"""Validación de CSV. Lee el archivo en una sola pasada, sin cargarlo entero en memoria."""
import csv
import io
from dataclasses import dataclass
from typing import BinaryIO

MAX_TRACKED_UNIQUES = 101  # más de 100 valores distintos = "demasiados" para ser una etiqueta
LABEL_MAX_UNIQUES = 50


class InvalidCsv(ValueError):
    """El archivo no cumple lo mínimo para entrenar. El mensaje es para el usuario."""


@dataclass
class ColumnInfo:
    name: str
    unique_count: int          # tope en 101
    is_label_candidate: bool   # pocas categorías distintas: puede ser la columna a predecir


@dataclass
class CsvInfo:
    delimiter: str
    row_count: int
    columns: list[ColumnInfo]


def validate_csv(raw: BinaryIO) -> CsvInfo:
    raw.seek(0)
    # Solo para adivinar el separador; la decodificación estricta ocurre más abajo.
    head = raw.read(8192).decode("utf-8-sig", errors="replace")
    if not head.strip():
        raise InvalidCsv("El archivo está vacío.")
    try:
        delimiter = csv.Sniffer().sniff(head, delimiters=",;\t|").delimiter
    except csv.Error:
        delimiter = ","

    raw.seek(0)
    text = io.TextIOWrapper(raw, encoding="utf-8-sig", newline="")
    try:
        reader = csv.reader(text, delimiter=delimiter)
        header = next(reader, None)
        if not header:
            raise InvalidCsv("El archivo está vacío.")
        names = [h.strip() for h in header]
        if len(names) < 2:
            raise InvalidCsv("El CSV necesita al menos 2 columnas: una con el texto y otra con su etiqueta.")
        if any(not n for n in names):
            raise InvalidCsv("Hay columnas sin nombre en el encabezado.")
        if len(set(names)) != len(names):
            raise InvalidCsv("Hay nombres de columna repetidos en el encabezado.")

        uniques: list[set[str]] = [set() for _ in names]
        rows = 0
        for line_no, row in enumerate(reader, start=2):
            if not row or all(not c.strip() for c in row):
                continue
            if len(row) != len(names):
                raise InvalidCsv(
                    f"La fila {line_no} tiene {len(row)} columnas y el encabezado {len(names)}."
                )
            rows += 1
            for i, value in enumerate(row):
                if len(uniques[i]) < MAX_TRACKED_UNIQUES:
                    uniques[i].add(value.strip())
        if rows == 0:
            raise InvalidCsv("El CSV no tiene filas de datos, solo el encabezado.")
    except UnicodeDecodeError:
        raise InvalidCsv("El archivo no está en UTF-8. Guárdalo como CSV UTF-8.") from None
    except csv.Error as e:
        raise InvalidCsv(f"El CSV tiene un formato inválido: {e}") from None
    finally:
        text.detach()  # no cerrar el archivo del llamador

    columns = [
        ColumnInfo(n, len(u), 2 <= len(u) <= LABEL_MAX_UNIQUES) for n, u in zip(names, uniques)
    ]
    return CsvInfo(delimiter=delimiter, row_count=rows, columns=columns)
