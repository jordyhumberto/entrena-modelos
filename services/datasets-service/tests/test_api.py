import pytest


CSV = b"texto,categoria\nhola,saludo\nadios,despedida\nbuenas,saludo\n"


def upload(client, content=CSV, filename="mi_dataset.csv", **data):
    return client.post("/datasets", files={"file": (filename, content, "text/csv")}, data=data)


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_el_bucket_se_prepara_al_arrancar(client, storage):
    assert storage.ready


def test_subir_dataset(client, storage):
    r = upload(client)
    assert r.status_code == 201
    body = r.json()
    assert body["name"] == "mi_dataset"
    assert body["row_count"] == 3 and body["delimiter"] == ","
    assert body["size_bytes"] == len(CSV)
    assert [c["name"] for c in body["columns"]] == ["texto", "categoria"]
    assert storage.files[body["storage_key"]] == CSV
    assert body["storage_bucket"] == "test-bucket"


def test_nombre_personalizado(client):
    assert upload(client, name="Mensajes").json()["name"] == "Mensajes"


def test_listar_y_obtener(client):
    a = upload(client, filename="a.csv").json()
    b = upload(client, filename="b.csv").json()
    ids = [d["id"] for d in client.get("/datasets").json()]
    assert set(ids) == {a["id"], b["id"]}
    assert client.get(f"/datasets/{a['id']}").json()["name"] == "a"


def test_paginacion(client):
    for i in range(3):
        upload(client, filename=f"d{i}.csv")
    assert len(client.get("/datasets?limit=2").json()) == 2
    assert len(client.get("/datasets?limit=2&offset=2").json()) == 1


def test_dataset_inexistente(client):
    assert client.get("/datasets/no-existe").status_code == 404
    assert client.delete("/datasets/no-existe").status_code == 404


def test_extension_incorrecta(client, storage):
    r = upload(client, filename="datos.txt")
    assert r.status_code == 422 and ".csv" in r.json()["detail"]
    assert not storage.files


def test_csv_invalido_no_se_guarda(client, storage):
    r = upload(client, content=b"a,b\n1,2\n3\n")
    assert r.status_code == 422 and "La fila 3" in r.json()["detail"]
    assert not storage.files and client.get("/datasets").json() == []


def test_archivo_vacio(client):
    assert upload(client, content=b"").status_code == 422


def test_archivo_demasiado_grande(client, storage):
    big = b"a,b\n" + b"x,y\n" * (400 * 1024)  # > 1 MB (límite de las pruebas)
    r = upload(client, content=big)
    assert r.status_code == 413 and not storage.files


def test_borrar_dataset(client, storage):
    d = upload(client).json()
    assert client.delete(f"/datasets/{d['id']}").status_code == 204
    assert client.get(f"/datasets/{d['id']}").status_code == 404
    assert d["storage_key"] not in storage.files


def test_si_falla_la_base_no_quedan_archivos(client, storage, monkeypatch):
    from sqlalchemy.orm import Session

    def boom(self):
        raise RuntimeError("base caída")

    monkeypatch.setattr(Session, "commit", boom)
    with pytest.raises(RuntimeError):
        upload(client)
    assert not storage.files
