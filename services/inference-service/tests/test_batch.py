import csv
import io

import pytest
from conftest import MODEL_ID
from test_api import add_model

from app.batch import TooManyRows, classify_csv
from app.db import Model


def post(client, content, name="lista.csv", **data):
    return client.post(f"/models/{MODEL_ID}/predict-file", files={"file": (name, content, "text/csv")}, data=data)


def parse(response):
    assert response.content.startswith(b"\xef\xbb\xbf")  # BOM para Excel
    return list(csv.reader(io.StringIO(response.content.decode("utf-8-sig"))))


def test_rellena_la_columna_vacia_y_agrega_la_confianza(client, Session):
    add_model(Session)
    r = post(client, b"texto,categoria\nhola buenos dias,\nchao me voy,\n")
    rows = parse(r)
    assert rows[0] == ["texto", "categoria", "confianza_%"]
    assert [x[1] for x in rows[1:]] == ["saludo", "despedida"]
    assert all(x[2].isdigit() and 0 < int(x[2]) <= 100 for x in rows[1:])
    assert r.headers["X-Rows-Classified"] == "2" and r.headers["X-Column-Created"] == "false"


def test_crea_la_columna_si_falta_y_conserva_el_orden(client, Session):
    add_model(Session)
    rows = parse(post(client, b"id,texto\n7,hola buenos dias\n3,chao me voy\n"))
    assert rows[0] == ["id", "texto", "categoria", "confianza_%"]
    assert [x[0] for x in rows[1:]] == ["7", "3"] and rows[1][2] == "saludo"


def test_respeta_etiquetas_existentes_filas_sin_texto_y_lineas_en_blanco(client, Session):
    add_model(Session)
    r = post(client, "texto,categoria,id\nhola buenos dias,reclamo,1\n,,2\n\nchao me voy,,4\n".encode())
    rows = parse(r)
    assert rows[0] == ["texto", "categoria", "id", "confianza_%"]
    assert rows[1][1] == "reclamo" and rows[1][3] == ""      # ya tenía etiqueta: no se toca
    assert rows[2][:3] == ["", "", "2"]                       # sin texto: queda sin etiqueta
    assert rows[3] == []                                      # la línea en blanco se conserva
    assert rows[4][1] == "despedida"
    assert (r.headers["X-Rows-Kept"], r.headers["X-Rows-Blank"], r.headers["X-Rows-Classified"]) == ("1", "1", "1")


def test_separador_punto_y_coma_y_tildes(client, Session):
    add_model(Session)
    r = post(client, "texto;categoría\nhola buenos días;\n".encode())
    assert r.content.decode("utf-8-sig").splitlines()[0] == "texto;categoría;confianza_%"


def test_columnas_elegidas(client, Session):
    add_model(Session)
    rows = parse(post(client, b"a,b\nhola buenos dias,x\n", text_column="a", label_column="resultado"))
    assert rows[0] == ["a", "b", "resultado", "confianza_%"] and rows[1][2] == "saludo"


@pytest.mark.parametrize("content,name,data,status", [
    (b"texto\nhola\n", "datos.xlsx", {}, 422),
    (b"\xff\xfe\x00", "a.csv", {}, 422),
    (b"", "a.csv", {}, 422),
    (b"texto,categoria\nhola,\n", "a.csv", {"text_column": "nada"}, 422),
    (b"texto,categoria\nhola,\n", "a.csv", {"text_column": "texto", "label_column": "texto"}, 422),
    (b"texto,categoria\nhola,a,b\n", "a.csv", {}, 422),
])
def test_archivos_invalidos(client, Session, content, name, data, status):
    add_model(Session)
    assert post(client, content, name, **data).status_code == status


def test_modelo_inexistente(client):
    assert client.post("/models/x/predict-file", files={"file": ("a.csv", b"texto\nhola\n")}).status_code == 404


def test_demasiadas_filas():
    class Nada:
        predict_many = staticmethod(lambda *_: [])

    with pytest.raises(TooManyRows):
        classify_csv(b"texto,categoria\nhola,\nhola,\nhola,\n", Nada, Model(id="x"), max_rows=2)


def test_el_limite_de_filas_responde_413(Session, storage, engine):
    from fastapi.testclient import TestClient

    from app.config import Settings
    from app.main import create_app

    add_model(Session)
    with TestClient(create_app(Settings(max_batch_rows=2), storage=storage, engine=engine)) as small:
        r = post(small, b"texto,categoria\n" + b"hola,\n" * 3)
    assert r.status_code == 413 and "máximo es 2" in r.json()["detail"]


def test_un_solo_encabezado_sin_filas(client, Session):
    add_model(Session)
    rows = parse(post(client, b"texto,categoria\n"))
    assert rows == [["texto", "categoria", "confianza_%"]]
