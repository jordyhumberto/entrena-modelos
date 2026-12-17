"""Clasifica un CSV completo: rellena la columna de etiqueta y añade la confianza."""
import csv
import io
from dataclasses import dataclass

TEXT_NAMES = ("texto", "text", "mensaje")
LABEL_NAMES = ("categoria", "categoría", "etiqueta", "label")
CONFIDENCE = "confianza_%"
MAX_CELL = 10_000


class BatchError(ValueError):
    """El archivo no se puede clasificar. El mensaje es para el usuario."""


class TooManyRows(BatchError):
    pass


@dataclass
class Summary:
    classified: int
    blank: int      # filas sin texto: se dejan sin etiqueta
    kept: int       # filas que ya traían etiqueta: se respetan
    created_column: bool


def _find(header: list[str], names: tuple[str, ...]) -> int | None:
    lowered = [h.lower() for h in header]
    for name in names:
        if name in lowered:
            return lowered.index(name)
    return None


def classify_csv(data: bytes, predictor, model, *, text_column: str | None = None,
                 label_column: str | None = None, max_rows: int = 2000) -> tuple[bytes, Summary]:
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise BatchError("El archivo no está en UTF-8. Guárdalo como CSV UTF-8.") from None
    if not text.strip():
        raise BatchError("El archivo está vacío.")
    try:
        delimiter = csv.Sniffer().sniff(text[:8192], delimiters=",;\t|").delimiter
    except csv.Error:
        delimiter = ","

    try:
        records = list(csv.reader(io.StringIO(text, newline=""), delimiter=delimiter))
    except csv.Error as e:
        raise BatchError(f"El CSV tiene un formato inválido: {e}") from None
    header = [h.strip() for h in records[0]]
    if any(not h for h in header):
        raise BatchError("Hay columnas sin nombre en el encabezado.")
    if len(set(header)) != len(header):
        raise BatchError("Hay nombres de columna repetidos en el encabezado.")

    if text_column is not None:
        if text_column not in header:
            raise BatchError(f"La columna de texto '{text_column}' no existe. Columnas: {header}")
        t = header.index(text_column)
    else:
        t = _find(header, TEXT_NAMES)
        t = 0 if t is None else t

    created = False
    if label_column is not None and label_column in header:
        label_idx = header.index(label_column)
    elif label_column is not None and label_column != "":
        header.append(label_column)           # una columna nueva con el nombre pedido
        label_idx, created = len(header) - 1, True
    else:
        found = _find(header, LABEL_NAMES)
        if found is not None and found != t:
            label_idx = found
        else:
            header.append("categoria")
            label_idx, created = len(header) - 1, True
    if label_idx == t:
        raise BatchError("La columna de texto y la de etiqueta deben ser distintas.")
    if CONFIDENCE in header:
        conf_idx = header.index(CONFIDENCE)
    else:
        header.append(CONFIDENCE)
        conf_idx = len(header) - 1

    width = len(header)
    original_width = len(records[0])
    rows: list[list[str] | None] = []
    todo: list[tuple[int, str]] = []
    blank = kept = 0
    for number, row in enumerate(records[1:], start=2):
        if not row or all(not c.strip() for c in row):
            rows.append(None)                  # línea en blanco: se conserva
            continue
        if len(row) > original_width:
            raise BatchError(f"La fila {number} tiene {len(row)} columnas y el encabezado {original_width}.")
        row = row + [""] * (width - len(row))
        rows.append(row)
        if label_idx < original_width and row[label_idx].strip():
            kept += 1
        elif not row[t].strip():
            blank += 1
        else:
            todo.append((len(rows) - 1, row[t].strip()[:MAX_CELL]))
    if len(todo) > max_rows:
        raise TooManyRows(f"El archivo tiene {len(todo)} textos para clasificar y el máximo es {max_rows}. "
                          "Divídelo en partes más pequeñas.")

    if todo:
        for (position, _), (label, confidence) in zip(todo, predictor.predict_many(model, [x for _, x in todo])):
            rows[position][label_idx] = label
            rows[position][conf_idx] = str(round(confidence * 100))

    out = io.StringIO(newline="")
    writer = csv.writer(out, delimiter=delimiter, lineterminator="\r\n")
    writer.writerow(header)
    for row in rows:
        writer.writerow(row if row is not None else [])
    # BOM para que Excel abra bien las tildes.
    return b"\xef\xbb\xbf" + out.getvalue().encode("utf-8"), Summary(len(todo), blank, kept, created)
