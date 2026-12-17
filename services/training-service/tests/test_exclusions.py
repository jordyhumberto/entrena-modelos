from sqlalchemy import create_engine, text
from test_processing import get, new_job, run

from app.db import init_db
from app.training import train
from conftest import CSV, DATASET_ID


def test_el_entrenamiento_guarda_las_filas_excluidas(client, datasets, Session):
    datasets.excluded = [3, 1]
    body = {"dataset_id": DATASET_ID, "text_column": "texto", "label_column": "categoria"}
    job_id = client.post("/jobs", json=body).json()["id"]
    assert get(Session, job_id).excluded_rows == [1, 3]


def test_las_filas_excluidas_no_se_usan(Session, storage, broker):
    job_id = new_job(Session, excluded_rows=[0, 1, 2])  # tres saludos
    run(job_id, Session, storage, broker)
    metrics = get(Session, job_id).metrics
    assert metrics["examples"] == 13 and metrics["excluded_rows"] == 3


def test_el_indice_cuenta_las_lineas_en_blanco():
    data = b"texto,tipo\nhola,a\n\nadios,b\nchao,b\n"
    # La fila 1 está en blanco; excluir la 2 quita "adios".
    _, labels, metrics = train(data, ",", "texto", "tipo", frozenset({2}))
    assert metrics["examples"] == 2 and metrics["excluded_rows"] == 1 and labels == ["a", "b"]


def test_excluir_demasiado_falla_con_mensaje(Session, storage, broker):
    job_id = new_job(Session, excluded_rows=list(range(8, 16)))  # todas las despedidas
    run(job_id, Session, storage, broker)
    job = get(Session, job_id)
    assert job.status == "failed" and "2 etiquetas" in job.error


def test_agrega_la_columna_nueva_a_una_tabla_vieja():
    engine = create_engine("sqlite://")
    init_db(engine)
    with engine.begin() as conn:  # deja la tabla como estaba antes de esta función
        conn.execute(text("ALTER TABLE jobs DROP COLUMN excluded_rows"))
    init_db(engine)
    with engine.connect() as conn:
        assert "excluded_rows" in [r[1] for r in conn.execute(text("PRAGMA table_info(jobs)"))]


def test_las_correcciones_se_guardan_y_se_aplican(client, datasets, Session, storage, broker):
    datasets.edits = {"0": {"categoria": "despedida"}}  # una fila de saludo pasa a despedida
    body = {"dataset_id": DATASET_ID, "text_column": "texto", "label_column": "categoria"}
    job_id = client.post("/jobs", json=body).json()["id"]
    assert get(Session, job_id).edits == {"0": {"categoria": "despedida"}}
    run(job_id, Session, storage, broker)
    assert get(Session, job_id).metrics["edited_cells"] == 1


def test_correcciones_cambian_los_datos_de_entrenamiento():
    from app.training import load_examples

    data = b"texto,tipo\nhola,a\nadios,b\nchao,b\n"
    texts, labels, _, _, corrected = load_examples(
        data, ",", "texto", "tipo", edits={1: {"tipo": "a"}, "2": {"texto": "hasta luego"}})
    assert labels == ["a", "a", "b"] and texts == ["hola", "adios", "hasta luego"] and corrected == 2


def test_no_se_corrigen_filas_excluidas():
    from app.training import load_examples

    data = b"texto,tipo\nhola,a\nadios,b\n"
    *_, corrected = load_examples(data, ",", "texto", "tipo", frozenset({1}), {1: {"tipo": "a"}})
    assert corrected == 0
