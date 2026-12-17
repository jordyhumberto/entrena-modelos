from test_api import upload

CSV = b"texto,categoria\nhola,saludo\n\nadios,despedida\nchao,despedida\n"


def make(client):
    return upload(client, CSV).json()["id"]


def edit(client, ds, row, column, value):
    return client.put(f"/datasets/{ds}/edits", json={"row": row, "column": column, "value": value})


def rows(client, ds, **params):
    return client.get(f"/datasets/{ds}/rows", params=params).json()["rows"]


def test_corregir_una_celda_muestra_el_valor_nuevo_y_el_original(client, storage):
    ds = make(client)
    assert edit(client, ds, 2, "categoria", "saludo").json() == {"edited_count": 1}
    row = next(r for r in rows(client, ds) if r["index"] == 2)
    assert row["values"] == ["adios", "saludo"] and row["originals"] == {"categoria": "despedida"}
    assert client.get(f"/datasets/{ds}").json()["edits"] == {"2": {"categoria": "saludo"}}
    assert CSV in storage.files.values()  # el archivo original no cambia


def test_corregir_dos_veces_reemplaza(client):
    ds = make(client)
    edit(client, ds, 0, "texto", "buenas")
    assert edit(client, ds, 0, "texto", "buenos dias").json() == {"edited_count": 1}
    assert rows(client, ds)[0]["values"][0] == "buenos dias"


def test_deshacer_con_nulo_o_con_el_valor_original(client):
    ds = make(client)
    edit(client, ds, 0, "texto", "buenas")
    assert edit(client, ds, 0, "texto", None).json() == {"edited_count": 0}
    edit(client, ds, 0, "texto", "buenas")
    assert edit(client, ds, 0, "texto", "hola").json() == {"edited_count": 0}
    assert rows(client, ds)[0]["originals"] == {}


def test_la_busqueda_usa_el_valor_corregido(client):
    ds = make(client)
    edit(client, ds, 3, "texto", "hasta luego")
    assert [r["index"] for r in rows(client, ds, q="hasta luego")] == [3]
    assert rows(client, ds, q="chao") == []


def test_rechaza_filas_o_columnas_inexistentes(client):
    ds = make(client)
    assert edit(client, ds, 1, "texto", "x").status_code == 422     # línea en blanco
    assert edit(client, ds, 99, "texto", "x").status_code == 422
    assert edit(client, ds, 0, "nada", "x").status_code == 422
    assert edit(client, "no-existe", 0, "texto", "x").status_code == 404


def test_deshacer_todas_y_conteos(client):
    ds = make(client)
    edit(client, ds, 0, "texto", "a")
    edit(client, ds, 2, "categoria", "saludo")
    assert client.get("/datasets").json()[0]["edited_count"] == 2
    assert client.delete(f"/datasets/{ds}/edits").json() == {"edited_count": 0}
    assert client.get(f"/datasets/{ds}").json()["edits"] == {}


def test_borrar_el_dataset_borra_sus_correcciones(client):
    ds = make(client)
    edit(client, ds, 0, "texto", "a")
    assert client.delete(f"/datasets/{ds}").status_code == 204
    assert edit(client, ds, 0, "texto", "a").status_code == 404
