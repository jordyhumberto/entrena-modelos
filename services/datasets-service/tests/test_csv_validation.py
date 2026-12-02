import io

import pytest

from app.csv_validation import InvalidCsv, validate_csv


def check(text: str, encoding="utf-8"):
    return validate_csv(io.BytesIO(text.encode(encoding)))


def test_csv_valido():
    info = check("texto,categoria\nhola,saludo\nadios,despedida\nque tal,saludo\n")
    assert info.delimiter == ","
    assert info.row_count == 3
    assert [c.name for c in info.columns] == ["texto", "categoria"]
    assert info.columns[0].unique_count == 3 and info.columns[0].is_label_candidate
    assert info.columns[1].unique_count == 2 and info.columns[1].is_label_candidate


def test_detecta_punto_y_coma_y_bom():
    info = check("\ufefftexto;categoria\nhola;a\nadios;b\n")
    assert info.delimiter == ";"
    assert info.columns[0].name == "texto"  # el BOM de Excel no ensucia el nombre


def test_ignora_filas_vacias():
    assert check("a,b\n1,x\n\n,\n2,y\n").row_count == 2


def test_columna_con_muchos_valores_no_es_etiqueta():
    rows = "\n".join(f"texto {i},{i}" for i in range(200))
    info = check("texto,id\n" + rows)
    assert info.columns[1].unique_count == 101 and not info.columns[1].is_label_candidate


@pytest.mark.parametrize("text,fragmento", [
    ("", "vacío"),
    ("   \n", "vacío"),
    ("texto,categoria\n", "no tiene filas"),
    ("solo\nuna\n", "al menos 2 columnas"),
    ("a,a\n1,2\n", "repetidos"),
    ("a,\n1,2\n", "sin nombre"),
    ("a,b\n1,2\n3\n", "La fila 3"),
])
def test_csv_invalido(text, fragmento):
    with pytest.raises(InvalidCsv, match=fragmento):
        check(text)


def test_no_utf8():
    with pytest.raises(InvalidCsv, match="UTF-8"):
        check("texto,categoria\nañejo,a\n", encoding="latin-1")
