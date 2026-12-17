"""Lectura de las filas de un CSV ya validado, para revisarlas en pantalla.

El número de fila (`index`) es la posición del registro después del encabezado,
empezando en 0 y contando también las líneas en blanco. training-service usa
exactamente la misma regla para saltarse las filas excluidas.
"""
import csv
import io
from dataclasses import dataclass


@dataclass
class Row:
    index: int
    values: list[str]          # ya con las correcciones aplicadas
    excluded: bool
    originals: dict[str, str]  # columna -> valor original, solo de las celdas corregidas


def _records(data: bytes, delimiter: str):
    reader = csv.reader(io.StringIO(data.decode("utf-8-sig"), newline=""), delimiter=delimiter)
    header = [h.strip() for h in next(reader)]
    return header, reader


def original_cell(data: bytes, delimiter: str, index: int, column: str) -> str:
    """Valor del CSV original en esa celda."""
    header, reader = _records(data, delimiter)
    position = header.index(column)
    for i, row in enumerate(reader):
        if i == index:
            return row[position]
    raise IndexError(index)


def valid_indices(data: bytes, delimiter: str) -> set[int]:
    """Filas que se pueden excluir: las que tienen datos."""
    _, reader = _records(data, delimiter)
    return {i for i, row in enumerate(reader) if row and any(c.strip() for c in row)}


def read_page(data: bytes, delimiter: str, excluded: set[int], edits: dict[int, dict[str, str]], *, view: str = "all",
              q: str = "", offset: int = 0, limit: int = 50):
    """Devuelve (columnas, total que cumple el filtro, filas de la página)."""
    header, reader = _records(data, delimiter)
    needle = q.strip().lower()
    total, page = 0, []
    for index, row in enumerate(reader):
        if not row or all(not c.strip() for c in row):
            continue
        is_excluded = index in excluded
        if (view == "excluded" and not is_excluded) or (view == "included" and is_excluded):
            continue
        originals = {}
        for column, value in edits.get(index, {}).items():
            position = header.index(column)
            originals[column], row[position] = row[position], value
        if needle and not any(needle in cell.lower() for cell in row):
            continue
        if offset <= total < offset + limit:
            page.append(Row(index, row, is_excluded, originals))
        total += 1
    return header, total, page
