import io
import tarfile

import pytest

from app import predictor
from app.db import Model
from app.transformer import unpack


def package(name: str) -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as tar:
        info = tarfile.TarInfo(name)
        info.size = 2
        tar.addfile(info, io.BytesIO(b"{}"))
    return buffer.getvalue()


def test_desempaqueta(tmp_path):
    unpack(package("config.json"), str(tmp_path))
    assert (tmp_path / "config.json").read_bytes() == b"{}"


def test_rechaza_rutas_fuera_de_la_carpeta(tmp_path):
    with pytest.raises(tarfile.TarError):
        unpack(package("../fuera.txt"), str(tmp_path / "dentro"))
    assert not (tmp_path / "fuera.txt").exists()


def test_usa_el_cargador_segun_el_algoritmo(storage, monkeypatch):
    class Fake:
        classes_ = ["a", "b"]

        def predict_proba(self, texts):
            return [[0.2, 0.8]]

    monkeypatch.setattr(predictor, "load_transformer", lambda data: Fake())
    model = Model(bucket="models", key=next(iter(storage.files))[1], algorithm="transformer")
    assert predictor.Predictor(storage).predict(model, "hola")[0] == ("b", 0.8)
