# datasets-service

Sube, valida, guarda y lista datasets (CSV). Es dueño de la base de datos `datasets`; ningún otro servicio la lee.

## Revisar y excluir filas

| Método | Ruta | Qué hace |
|---|---|---|
| GET | `/datasets/{id}/rows` | Filas con `offset`, `limit`, `q` (búsqueda) y `view` (`all`, `included`, `excluded`) |
| POST | `/datasets/{id}/exclusions` | `{"rows": [3, 7], "excluded": true}` excluye; `false` vuelve a incluir |
| DELETE | `/datasets/{id}/exclusions` | Vuelve a incluir todas |

| PUT | `/datasets/{id}/edits` | `{"row": 3, "column": "categoria", "value": "reclamo"}` corrige una celda; `value: null` (o el valor original) la deshace |
| DELETE | `/datasets/{id}/edits` | Deshace todas las correcciones |

Las filas de `/rows` traen los valores ya corregidos y, en `originals`, el valor original de cada celda corregida.
`GET /datasets/{id}` devuelve además `edits` ({fila: {columna: valor}}).

El CSV original nunca se modifica: las exclusiones y las correcciones (tabla `cell_edits`) se guardan aparte (tabla `excluded_rows`).
El número de fila empieza en 0 después del encabezado y cuenta también las líneas en blanco.
`GET /datasets/{id}` devuelve además `excluded_rows`.

## Endpoints (vía gateway: `/datasets/...`)

| Método | Ruta | Qué hace |
|---|---|---|
| POST | `/datasets` | Sube un CSV (`multipart/form-data`: `file`, opcional `name`). Responde 201 con los metadatos |
| GET | `/datasets` | Lista (`limit`, `offset`) |
| GET | `/datasets/{id}` | Detalle: columnas, filas, separador, bucket y clave del archivo |
| DELETE | `/datasets/{id}` | Borra el registro y el archivo |
| GET | `/health` | Estado |

Validación: extensión `.csv`, UTF-8, mínimo 2 columnas con nombre y sin repetir, al menos 1 fila de datos, todas las filas con el mismo número de columnas. Detecta el separador (`,` `;` tab `|`) y marca como `is_label_candidate` las columnas con 2 a 50 valores distintos. Errores: 422 (archivo inválido), 413 (supera `MAX_UPLOAD_MB`).

## Configuración (variables de entorno)

| Variable | Por defecto | Notas |
|---|---|---|
| `DATABASE_URL` | `sqlite:///./datasets.db` | En Docker: PostgreSQL. En AWS: RDS |
| `S3_ENDPOINT_URL` | vacío | MinIO en local. Vacío en AWS (S3 real) |
| `S3_ACCESS_KEY`, `S3_SECRET_KEY` | vacío | En AWS, mejor un rol IAM y dejarlos vacíos |
| `S3_BUCKET` | `datasets` | Se crea al arrancar si no existe |
| `S3_REGION` | `us-east-1` | |
| `MAX_UPLOAD_MB` | `50` | |

## Uso local (Python 3.12)

```bash
python -m venv .venv
.venv/Scripts/pip install -r requirements-dev.txt   # en Linux/Mac: .venv/bin/pip
.venv/Scripts/python -m pytest
```

Las pruebas usan SQLite en memoria y un almacenamiento falso, así que no necesitan Docker.
Para ejecutar el servicio con todo lo demás: `cd ../../infra && docker compose up -d --build`.
