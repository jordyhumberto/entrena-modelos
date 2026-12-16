# inference-service

Usa los modelos entrenados. Es dueño de la base de datos `models`.

Son dos procesos con la misma imagen:

- **API** (`uvicorn app.main:app`): lista modelos y clasifica textos.
- **Consumidor** (`python -m app.consumer`): escucha `model.trained` y registra cada modelo.

## Endpoints (vía gateway: `/models/...`)

| Método | Ruta | Qué hace |
|---|---|---|
| GET | `/models` | Lista (`limit`, `offset`) |
| GET | `/models/{id}` | Etiquetas y métricas de un modelo |
| POST | `/models/{id}/predict` | `{"text"}` → `label`, `confidence` y `scores` por etiqueta |

## Cómo funciona

- El modelo se descarga de S3/MinIO la primera vez que se usa y queda en memoria
  (los `MODEL_CACHE_SIZE` usados más recientemente, 5 por defecto).
- Un evento repetido no duplica el modelo.
- Cargar un archivo joblib ejecuta código, así que solo se aceptan modelos del bucket
  propio y de la carpeta de ese modelo.
- La versión de scikit-learn debe ser la misma que en `training-service`.

## Configuración

`DATABASE_URL`, `RABBITMQ_URL`, `S3_ENDPOINT_URL` (vacío en AWS), `S3_ACCESS_KEY`, `S3_SECRET_KEY`, `S3_REGION`, `MODELS_BUCKET` (def. `models`), `MODEL_CACHE_SIZE`.

## Pruebas (Python 3.12)

```bash
python -m venv .venv
.venv/Scripts/pip install -r requirements-dev.txt
.venv/Scripts/python -m pytest
```

No necesitan Docker.
