# training-service

Registra entrenamientos y los ejecuta. Es dueño de la base de datos `training`.

Son dos procesos con la misma imagen:

- **API** (`uvicorn app.main:app`): guarda el trabajo y lo publica en la cola.
- **Worker** (`python -m app.worker`): toma trabajos de la cola y entrena. Se pueden levantar varias copias.

## Endpoints (vía gateway: `/jobs/...`)

| Método | Ruta | Qué hace |
|---|---|---|
| POST | `/jobs` | `{"dataset_id", "text_column", "label_column", "device": "auto"}` |
| GET | `/jobs` | Lista (`limit`, `offset`) |
| GET | `/jobs/{id}` | Estado (`queued`, `running`, `done`, `failed`), métricas y error |

Hay dos algoritmos:

- `logreg` (TF-IDF + regresión logística): rápido, solo CPU. Cola `training.jobs`.
- `transformer` (fine-tuning de `distilbert-base-multilingual-cased`): `device` puede ser `auto`, `gpu` o `cpu`.
  Cola `training.jobs.transformers`, atendida por `Dockerfile.transformers`. El dispositivo usado queda en `metrics.device`.

Variables del worker de Transformers: `WORKER_QUEUE`, `BASE_MODEL`, `TRAIN_EPOCHS` (4), `TRAIN_BATCH_SIZE` (16), `HF_HOME` (caché del modelo base).

## Filas excluidas y celdas corregidas

Al crear un entrenamiento se guarda una copia de las filas excluidas (`jobs.excluded_rows`) y de las
correcciones de celdas (`jobs.edits`) vigentes en el dataset, así cada entrenamiento sabe con qué datos
se hizo aunque después cambien. El resultado incluye `metrics.excluded_rows` y `metrics.edited_cells`.

Las columnas nuevas de la tabla se agregan solas al arrancar (`add_missing_columns`) hasta que haya
migraciones con Alembic.

## Mensajes

| Cola / intercambio | Contenido |
|---|---|
| `training.jobs` | `{"job_id"}`: un solo worker lo recibe |
| `events` con clave `model.trained` | `model_id`, `bucket`, `key`, `labels`, `algorithm`, `metrics`. Se retiene en `inference.model-trained` |

Repetir un mensaje no rompe nada: un trabajo se toma de forma atómica y solo su dueño escribe el resultado.

## Métricas

Se apartan cerca del 20 % de los ejemplos para medir `accuracy` y `f1_macro`; el modelo final se entrena con todos.
Con muy pocos datos (menos de 10, o una etiqueta con un solo ejemplo) las métricas quedan en `null`.

## Configuración

`DATABASE_URL`, `RABBITMQ_URL`, `DATASETS_URL`, `S3_ENDPOINT_URL` (vacío en AWS), `S3_ACCESS_KEY`, `S3_SECRET_KEY`, `S3_REGION`, `MODELS_BUCKET` (def. `models`).

## Pruebas (Python 3.12)

```bash
python -m venv .venv
.venv/Scripts/pip install -r requirements-dev.txt
.venv/Scripts/python -m pytest
```

No necesitan Docker.

## Dos workers en local

```bash
cd ../../infra
docker compose up -d --build --scale training-worker=2
```
