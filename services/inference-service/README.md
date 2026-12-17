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

| POST | `/models/{id}/predict-file` | Sube un CSV (`file`, y opcionalmente `text_column` y `label_column`) y devuelve el CSV con la etiqueta y la columna `confianza_%` |

### Clasificar un archivo

- Columna de texto: la indicada, o `texto`/`text`/`mensaje`, o la primera. Columna de etiqueta: la indicada, o `categoria`/`etiqueta`/`label`, o una columna nueva `categoria`.
- Una fila que ya trae etiqueta se respeta; una fila sin texto queda sin etiqueta; las líneas en blanco se conservan.
- La respuesta lleva BOM (para Excel) y las cabeceras `X-Rows-Classified`, `X-Rows-Blank`, `X-Rows-Kept` y `X-Column-Created`.
- Límites: `MAX_BATCH_ROWS` (2000) y `MAX_BATCH_MB` (5). Pasarse da un 413.
- En una prueba local, 2000 textos cortos con el modelo Transformer en CPU tardaron unos 6 segundos. El gateway espera hasta `UPSTREAM_TIMEOUT` (120 s en Compose).

## Cómo funciona

- El modelo se descarga de S3/MinIO la primera vez que se usa y queda en memoria
  (los `MODEL_CACHE_SIZE` usados más recientemente, 5 por defecto).
- Un evento repetido no duplica el modelo.
- Cargar un archivo joblib ejecuta código, así que solo se aceptan modelos del bucket
  propio y de la carpeta de ese modelo.
- La versión de scikit-learn debe ser la misma que en `training-service`.

## Configuración

`DATABASE_URL`, `RABBITMQ_URL`, `S3_ENDPOINT_URL` (vacío en AWS), `S3_ACCESS_KEY`, `S3_SECRET_KEY`, `S3_REGION`, `MODELS_BUCKET` (def. `models`), `MODEL_CACHE_SIZE`, `MAX_BATCH_ROWS`, `MAX_BATCH_MB`.

## Pruebas (Python 3.12)

```bash
python -m venv .venv
.venv/Scripts/pip install -r requirements-dev.txt
.venv/Scripts/python -m pytest
```

No necesitan Docker.
