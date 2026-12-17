# PLAN.md — Arquitectura y plan de desarrollo

> Plan inicial. El proyecto se construye como **microservicios**, también con fines de aprendizaje.

## 1. Entorno detectado

- Windows 11, Python 3.14, Node 22, Git 2.54, GitHub CLI instalado.
- GPU: NVIDIA RTX 4050 Laptop (6 GB). Sirve para entrenar modelos pequeños y medianos.
- Python 3.14 es muy reciente y PyTorch podría no soportarlo aún: se usará un entorno virtual con 3.12 o 3.13 si hace falta.
- En Windows, Docker accede a la GPU mediante WSL2 y el NVIDIA Container Toolkit. Es lo más delicado de configurar, así que al inicio `training-service` puede correr directamente en la máquina y el resto en Docker.

## 2. Arquitectura

### Servicios y bases de datos

```mermaid
flowchart TD
    C["Cliente web<br/>React + Vite + TypeScript"] --> G["gateway<br/>FastAPI"]
    G --> D["datasets-service<br/>Subir y validar CSV"]
    G --> T["training-service<br/>Entrena en CPU o GPU"]
    G --> I["inference-service<br/>Clasifica texto"]
    D --> DB1[("BD datasets")]
    T --> DB2[("BD entrenamientos")]
    I --> DB3[("BD modelos")]
```

Cada microservicio es dueño de su base de datos; ningún otro servicio la toca directamente.

### Infraestructura compartida

```mermaid
flowchart LR
    D["datasets-service"] -->|guarda CSV| M[("MinIO<br/>CSV y modelos")]
    T["training-service"] <-->|lee CSV, guarda modelo| M
    T -->|modelo entrenado| R{{"RabbitMQ"}}
    R --> I["inference-service"]
    M -->|carga modelo| I
```

- **MinIO**: almacén de archivos compatible con S3 para CSV y modelos.
- **RabbitMQ**: broker de mensajes. Cuando termina un entrenamiento, `training-service` publica un evento y `inference-service` lo recibe, sin que se llamen directamente.

## 3. Tecnologías

| Pieza | Elección |
|---|---|
| Cliente | React + Vite + TypeScript |
| Servicios | Python + FastAPI |
| Bases de datos | PostgreSQL, una por servicio (SQLite no sirve con varias copias de un servicio) |
| Mensajería | RabbitMQ |
| Archivos | MinIO |
| ML clásico (CPU) | scikit-learn (TF-IDF + regresión logística) |
| ML profundo (GPU/CPU) | PyTorch + Hugging Face Transformers |
| Dispositivo | `torch.cuda.is_available()`: GPU si existe, CPU si no; se puede forzar CPU |
| Orquestación local | Docker Compose (fase 1) y `k3d` (fase 3) |
| Infraestructura como código | Terraform (fases 2 y 4) |

## 4. Responsabilidades

- **gateway**: único punto de entrada del cliente; enruta peticiones.
- **datasets-service**: subir, validar y listar CSV; detectar columnas y etiquetas.
- **training-service**: crear entrenamientos, ejecutarlos (worker) y llevar su estado y métricas.
- **inference-service**: cargar modelos entrenados y clasificar texto.

## 5. API (borrador, vía gateway)

- `POST /datasets` · `GET /datasets`
- `POST /jobs` · `GET /jobs` · `GET /jobs/{id}`
- `GET /models` · `POST /models/{id}/predict` · `POST /models/{id}/predict-file`

## 6. Lista de pendientes

**Base**
- [x] Estructura de carpetas (`services/`, `client/`, `infra/`) y `.gitignore`
- [x] Docker Compose con RabbitMQ y MinIO (`infra/docker-compose.yml`)

**gateway**
- [x] Servicio FastAPI con enrutado hacia los otros servicios (`services/gateway`)

**datasets-service**
- [x] Subida y validación de CSV
- [x] Guardado en MinIO y metadatos en su BD (PostgreSQL)

**training-service**
- [x] Creación de entrenamientos y estados (en cola, entrenando, terminado, fallido)
- [x] Worker que consume la cola de RabbitMQ
- [x] Entrenamiento scikit-learn en CPU
- [x] Guardado de modelo en MinIO y métricas en su BD
- [x] Publicación del evento de modelo entrenado
- [x] Fine-tuning con Transformers y selección CPU/GPU (cola y worker propios; GPU con `docker-compose.gpu.yml`)

**inference-service**
- [x] Consumo del evento y registro del modelo
- [x] Carga del modelo desde MinIO y endpoint de predicción

**Revisión de datasets**
- [x] Ver las filas de un dataset (paginación, búsqueda y filtro)
- [x] Excluir filas y volver a incluirlas; cada entrenamiento guarda qué filas excluyó
- [x] Corregir el texto o la etiqueta de una celda (las correcciones se guardan aparte, sin tocar el CSV original, y se pueden deshacer)

**Ayuda al usuario**
- [x] Plantilla CSV descargable e instrucciones en la pantalla Datos
- [x] Aviso claro si se intenta subir un Excel (`.xlsx`)
- [x] Guía paso a paso del entrenamiento y uso de los modelos (pantalla `/guia`)
- [x] Clasificar un archivo CSV completo (pantalla `/clasificar-archivo`): devuelve el mismo archivo con etiqueta y confianza
- [ ] (Opcional) Clasificar archivos muy grandes en segundo plano, como los entrenamientos
- [ ] (Opcional) Aceptar archivos Excel directamente

**Cliente**
- [x] Proyecto base y enrutado
- [x] Pantalla Datasets (subir CSV, listar y borrar)
- [x] Pantalla Entrenamientos (crear, elegir columnas, ver estados); la opción GPU llega con `feat/entrenamiento-gpu`
- [x] Pantalla Clasificar (elegir modelo, escribir texto, ver resultado)

**Fase 3 (Kubernetes local)**: ver pasos y ramas en [docs/fase-3-kubernetes.md](docs/fase-3-kubernetes.md)
- [ ] Clúster k3d con registro local e ingress-nginx
- [ ] Imagen de la web (nginx) para servirla desde el clúster
- [ ] PostgreSQL, RabbitMQ y MinIO en el clúster (StatefulSets)
- [ ] Deployments, Services y sondas de los servicios
- [ ] Ingress y prueba completa desde el navegador
- [ ] Escalado de workers, HPA y autorreparación (opcional: KEDA)

**Fase 2 (AWS)**: ver pasos y ramas en [docs/fase-2-aws.md](docs/fase-2-aws.md)
- [ ] Estado remoto de Terraform y alerta de presupuesto
- [ ] Red, grupos de seguridad y repositorios ECR
- [ ] S3, RDS, Amazon MQ y secretos
- [ ] ECS Fargate, balanceador y servicios
- [ ] Cliente en S3 + CloudFront
- [ ] Prueba completa y `terraform destroy`

**Transversal**
- [ ] Pruebas automáticas por servicio
- [x] Docker Compose completo, incluida la GPU

## 7. Ramas

Una rama por tarea, mergeada a `main`, con prefijos de tipo (`docs/`, `chore/`, `feat/`, `fix/`, `test/`).

| Rama | Contenido |
|---|---|
| `docs/readme-plan` | README y PLAN |
| `chore/estructura-proyecto` | Carpetas, `.gitignore`, Compose con RabbitMQ y MinIO |
| `feat/gateway` | Gateway FastAPI |
| `feat/datasets-service` | Servicio de datasets |
| `feat/training-service-cpu` | Entrenamiento en CPU con cola |
| `feat/inference-service` | Servicio de inferencia |
| `feat/client-base` | Cliente y pantallas |
| `feat/entrenamiento-gpu` | Transformers y selección CPU/GPU |

## 8. Fases

| Fase | Qué se hace | Qué se aprende |
|---|---|---|
| 1 | Docker Compose en una máquina normal | Microservicios, colas, entrenamiento, GPU local |
| 2 | AWS con ECS Fargate, infraestructura con Terraform | Nube, S3, RDS, balanceador, secretos |
| 3 | Kubernetes en local con `k3d` | Conceptos de Kubernetes sin costo ni riesgo |
| 4 | Kubernetes en AWS con EKS, infraestructura con Terraform | Kubernetes real, escalado automático y GPU en la nube |

Cada fase añade una sola cosa nueva respecto a la anterior.

### Fase 1: funciona en una máquina normal
Todo corre en local (Docker Compose o procesos sueltos), sin cuentas ni costos en la nube.

### Fase 2: lista para AWS (ECS Fargate)
> Plan detallado, costos y pasos en [docs/fase-2-aws.md](docs/fase-2-aws.md).

Se despliega en servicios de AWS, y la infraestructura se describe con Terraform. Para que el salto sea sencillo, **la fase 1 se diseña ya pensando en ella**:

| Principio (aplica desde la fase 1) | Fase 1 (local) | Fase 2 (AWS) |
|---|---|---|
| Archivos mediante el protocolo S3, siempre detrás de una interfaz de almacenamiento | MinIO | Amazon S3 (solo cambian URL y credenciales) |
| Base de datos con SQLAlchemy y la URL en una variable de entorno | PostgreSQL en Docker | Amazon RDS (PostgreSQL) |
| Mensajería detrás de una interfaz de publicación y consumo | RabbitMQ en Docker | Amazon MQ (RabbitMQ gestionado) o SQS |
| Un contenedor por servicio, configurado solo por variables de entorno | Docker Compose | ECS con Fargate |
| Entrada única con rutas por prefijo | gateway | Application Load Balancer o API Gateway |
| Entrenamiento con GPU en un contenedor separado | Tu RTX 4050 | EC2 con GPU o SageMaker |
| Cliente web estático | Servidor de desarrollo | S3 + CloudFront |
| Secretos fuera del código | Archivo `.env` | Secrets Manager |

Reglas para no cerrarnos puertas:
- Ningún servicio escribe en rutas del disco local: todo archivo va por la interfaz de almacenamiento.
- Ninguna dirección, usuario o contraseña va escrito en el código: todo sale de variables de entorno.
- Ningún servicio lee la base de datos de otro.
- Los servicios no guardan estado propio: se pueden apagar y volver a levantar sin perder nada.

### Fase 3: Kubernetes en local
> Plan detallado, pasos y ramas en [docs/fase-3-kubernetes.md](docs/fase-3-kubernetes.md). Se hará **antes** que la fase 2, porque no necesita cuenta de nube ni cuesta dinero.

Opcional y con fines de aprendizaje. Se prueba en local con `k3d` (más ligero que `kind` y fácil de exponer al navegador), sin costo. Se instala el mismo controlador de entrada que se usará en EKS (ingress-nginx) en lugar del Traefik que trae K3s. Como los servicios ya cumplen las reglas de la fase 2, solo hay que escribir los archivos de despliegue (Deployments, Services, Ingress, HPA); el código no cambia.

### Fase 4: Kubernetes en AWS (EKS)
Se llevan a EKS los archivos de despliegue de la fase 3. Lo nuevo es la parte de AWS: el clúster, el balanceador, el acceso a S3 y RDS y los nodos con GPU. Se reutilizan los servicios de AWS aprendidos en la fase 2.

- **Infraestructura como código** con Terraform (la misma herramienta de la fase 2): el clúster se crea y se destruye con un comando.
- **Costos**: EKS cobra por el clúster aunque no tenga tráfico (del orden de 70 USD al mes; verificar el precio vigente) más las máquinas, y las de GPU son las más caras. Crear el clúster, probar y **destruirlo el mismo día**.
- **Alertas de presupuesto** en AWS activadas desde la fase 2, antes de crear ningún recurso de pago.

## 9. Escalado horizontal

El sistema debe crecer agregando copias de un servicio, no agrandando una máquina.

- Cada servicio puede tener varias copias detrás del gateway o de un balanceador.
- **PostgreSQL** desde el inicio: SQLite es un archivo local y no soporta varias copias escribiendo.
- **Varios workers sobre la misma cola**: RabbitMQ entrega cada entrenamiento a un solo worker. Un trabajo nunca debe ejecutarse a la vez en dos workers.
- **Mensajes repetidos**: cada consumidor debe ser idempotente (procesar dos veces el mismo mensaje no rompe nada).
- **Inferencia**: cada copia carga el modelo desde MinIO/S3 a su memoria y se entera de modelos nuevos por el evento de RabbitMQ.
- **GPU**: cada worker con GPU necesita la suya. En local se prueba el reparto con workers de CPU; en la nube se escalan máquinas con GPU.
- Prueba de la fase 1: levantar 2 copias de `training-service` (`docker compose up --scale`) y comprobar que se reparten los entrenamientos.

## 10. Para explorar en el futuro

Alternativas que se descartaron por ahora para no repetir trabajo, pero que se quieren probar más adelante:

- **`kind`** en lugar de `k3d`: Kubernetes estándar, el mismo que usa EKS. Sirve para comparar y notar las diferencias.
- **`eksctl`** en lugar de Terraform: la herramienta de línea de comandos específica de EKS, más rápida para crear solo el clúster.
- **Alternativas a MinIO** (RustFS, SeaweedFS, Garage): MinIO dejó de publicar imágenes oficiales de Docker a fines de 2025. En la fase 1 usamos la última copia congelada de Bitnami (`bitnamilegacy/minio`), válida solo para desarrollo local. Como el servicio habla el protocolo S3, cambiar de almacén es cambiar la imagen y las variables de entorno.
- **OpenTofu**: versión de código abierto de Terraform con el mismo funcionamiento.
- **Kubernetes integrado de Docker Desktop**: opción de un solo nodo, sin instalar nada extra.

## 11. Decisiones pendientes

Para empezar la fase 3 (detalle en [docs/fase-3-kubernetes.md](docs/fase-3-kubernetes.md), sección 10): instalar `k3d`, revisar la memoria de Docker Desktop y decidir si se incluye KEDA.

Para empezar la fase 2 (detalle en [docs/fase-2-aws.md](docs/fase-2-aws.md), sección 10):

1. Cuenta de AWS y usuario que no sea el raíz.
2. Región (recomendada: `us-east-1`).
3. GPU en la fase 2: Transformers en CPU (recomendado) o instancia EC2 con GPU.
4. Dominio propio: por defecto no.
5. Correo para las alertas de presupuesto.
