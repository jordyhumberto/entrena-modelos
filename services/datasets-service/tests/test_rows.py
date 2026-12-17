from test_api import upload

CSV = (b"texto,categoria\nhola,saludo\n\nadios,despedida\nbuenas tardes,saludo\nchao,despedida\n")


def make(client):
    return upload(client, CSV).json()["id"]


def rows(client, ds, **params):
    return client.get(f"/datasets/{ds}/rows", params=params).json()


def exclude(client, ds, indices, excluded=True):
    return client.post(f"/datasets/{ds}/exclusions", json={"rows": indices, "excluded": excluded})


def test_las_filas_cuentan_las_lineas_en_blanco(client):
    page = rows(client, make(client))
    assert page["columns"] == ["texto", "categoria"] and page["total"] == 4
    assert [r["index"] for r in page["rows"]] == [0, 2, 3, 4]  # la 1 está en blanco
    assert page["rows"][1]["values"] == ["adios", "despedida"]


def test_paginacion_y_busqueda(client):
    ds = make(client)
    page = rows(client, ds, limit=2, offset=2)
    assert page["total"] == 4 and [r["index"] for r in page["rows"]] == [3, 4]
    assert [r["index"] for r in rows(client, ds, q="TARDES")["rows"]] == [3]


def test_excluir_y_volver_a_incluir(client):
    ds = make(client)
    assert exclude(client, ds, [2, 3]).json() == {"excluded_count": 2}
    assert exclude(client, ds, [2, 3]).json() == {"excluded_count": 2}  # repetir no duplica
    assert client.get(f"/datasets/{ds}").json()["excluded_rows"] == [2, 3]
    assert [r["index"] for r in rows(client, ds, view="excluded")["rows"]] == [2, 3]
    assert [r["index"] for r in rows(client, ds, view="included")["rows"]] == [0, 4]

    assert exclude(client, ds, [2], excluded=False).json() == {"excluded_count": 1}
    assert [r["index"] for r in rows(client, ds, view="excluded")["rows"]] == [3]


def test_restaurar_todas(client):
    ds = make(client)
    exclude(client, ds, [0, 2, 3, 4])
    assert client.delete(f"/datasets/{ds}/exclusions").json() == {"excluded_count": 0}
    assert rows(client, ds, view="excluded")["total"] == 0


def test_filas_inexistentes_o_en_blanco(client):
    ds = make(client)
    assert exclude(client, ds, [1]).status_code == 422   # línea en blanco
    assert exclude(client, ds, [99]).status_code == 422
    assert exclude(client, ds, []).status_code == 422


def test_la_lista_trae_el_conteo(client):
    ds = make(client)
    exclude(client, ds, [0])
    assert client.get("/datasets").json()[0]["excluded_count"] == 1


def test_borrar_dataset_borra_sus_exclusiones(client):
    ds = make(client)
    exclude(client, ds, [0])
    assert client.delete(f"/datasets/{ds}").status_code == 204
    assert client.get(f"/datasets/{ds}/rows").status_code == 404


def test_dataset_inexistente(client):
    assert client.get("/datasets/x/rows").status_code == 404
    assert exclude(client, "x", [0]).status_code == 404
