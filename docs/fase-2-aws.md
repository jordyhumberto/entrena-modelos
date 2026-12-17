# Fase 2: AWS con ECS Fargate y Terraform

> Plan, todavía sin ejecutar. No se crea ningún recurso de AWS hasta que se apruebe cada paso.
> Los precios son estimaciones para tener un orden de magnitud: **hay que verificarlos en la
> [calculadora de AWS](https://calculator.aws/) antes de crear nada.**

## 1. Objetivo

Llevar lo que ya funciona en Docker Compose a AWS, describiendo toda la infraestructura con
Terraform para poder crearla y **destruirla con un comando**. El código de los servicios casi
no cambia: solo cambian las variables de entorno (por eso la fase 1 se diseñó así).

## 2. De Compose a AWS

| Hoy (Compose) | En AWS | Notas |
|---|---|---|
| `postgres` | **RDS PostgreSQL** | Una instancia con las 3 bases (`datasets`, `training`, `models`) para abaratar. Cada servicio sigue usando solo la suya. |
| `minio` | **S3** (2 buckets) | `S3_ENDPOINT_URL` vacío y sin claves: boto3 usa el rol de la tarea. |
| `rabbitmq` | **Amazon MQ for RabbitMQ** | El código no cambia (solo la URL pasa a `amqps://`). Alternativa SQS/SNS: ver sección 7. |
| `gateway`, `datasets-service`, `training-service`, `inference-service` | 4 servicios **ECS Fargate** | |
| `training-worker`, `inference-consumer` | 2 servicios ECS Fargate (sin puerto) | Escalan con el tamaño de la cola. |
| `training-worker-transformers` | ECS Fargate **en CPU** | **Fargate no tiene GPU**. Ver sección 6. |
| Puerto 8000 | **Application Load Balancer** | Apunta solo al gateway. |
| `client` (servidor de desarrollo) | **S3 + CloudFront** | CloudFront también reenvía la API al balanceador (sección 4). |
| `infra/.env` | **Secrets Manager** | Contraseñas de RDS y Amazon MQ. |
| Imágenes locales | **ECR** | Un repositorio por imagen. |

## 3. Arquitectura

```mermaid
flowchart TD
    U["Navegador"] --> CF["CloudFront"]
    CF -->|"/ (archivos)"| S3C[("S3<br/>cliente web")]
    CF -->|"/datasets /jobs /models"| ALB["Application Load Balancer"]
    ALB --> G["gateway"]
    subgraph ECS["ECS Fargate"]
        G --> D["datasets-service"]
        G --> T["training-service"]
        G --> I["inference-service"]
        W["training-worker"]
        WT["training-worker-transformers"]
        IC["inference-consumer"]
    end
    D & T & I & IC & W & WT --> RDS[("RDS PostgreSQL<br/>3 bases")]
    D & W & WT & I --> S3[("S3<br/>datasets y modelos")]
    T & W & WT & IC --> MQ{{"Amazon MQ<br/>RabbitMQ"}}
```

## 4. Decisiones de diseño

1. **CloudFront delante de todo.** El cliente usa HTTPS, y un navegador no deja que una página
   HTTPS llame a una API HTTP. En vez de comprar un dominio y certificado, CloudFront (que ya trae
   HTTPS en su dirección `*.cloudfront.net`) sirve los archivos del cliente y reenvía las rutas
   `/datasets`, `/jobs` y `/models` al balanceador. Así cliente y API comparten origen: **sin CORS**.
2. **Red barata para aprender.** Un NAT Gateway cuesta unos 32 USD al mes aunque no se use. Se
   colocan las tareas en subredes públicas con IP pública y grupos de seguridad estrictos
   (solo el balanceador puede hablar con el gateway; RDS y Amazon MQ en subredes privadas, sin
   internet). Es menos "de producción", pero se documenta el cambio a NAT.
3. **Descubrimiento de servicios con ECS Service Connect**: el gateway sigue llamando a
   `http://datasets-service:8000`, igual que en Compose.
4. **Sin claves en el código ni en las tareas**: cada servicio tiene un rol de IAM con solo los
   permisos que necesita (por ejemplo, `datasets-service` solo toca el bucket de datasets).
5. **Los buckets los crea Terraform.** El código intenta crear el bucket si no existe; en AWS
   ya existe, así que basta con permiso de lectura de metadatos.
6. **Estado de Terraform en S3** (con bloqueo), creado por un paso previo de "arranque".

## 5. Costos estimados

Si se deja **encendido todo el tiempo** (precios aproximados de `us-east-1`, a verificar):

| Pieza | USD/mes |
|---|---|
| Application Load Balancer | 17–22 |
| RDS `db.t4g.micro` + 20 GB | 15–20 |
| Amazon MQ `mq.t3.micro` (una instancia) | ~25 |
| 6 tareas Fargate pequeñas (0,25 vCPU / 0,5 GB) | ~50 |
| Worker de Transformers en CPU (2 vCPU / 8 GB) | ~70 si está siempre encendido |
| S3, CloudFront, ECR, Secrets Manager, registros | 3–8 |
| **Total aproximado** | **~180–200 (6–7 al día)** |

Por eso la regla es: **crear, probar y destruir el mismo día.** Además:

- El worker de Transformers arranca con `desired_count = 0` (apagado) y se enciende solo para probar.
- Antes de crear nada, una **alerta de presupuesto** (por ejemplo, aviso a 5, 10 y 20 USD).
- `terraform destroy` al terminar y revisar la consola de costos al día siguiente.

## 6. La GPU en esta fase

Fargate no ofrece GPU. Opciones:

| Opción | Qué implica | Costo aproximado |
|---|---|---|
| **A. Transformers en CPU (recomendada)** | Sin cambios. Más lento, pero demuestra todo el flujo. La GPU real se aprende en la fase 4. | Incluido arriba |
| B. Instancia EC2 con GPU (`g4dn.xlarge`) dentro del clúster ECS | Hay que pedir cuota de instancias GPU en AWS y manejar capacidad EC2 | ~0,53 USD/hora encendida |

Se empieza con la **A**. La B queda como paso opcional al final.

## 7. Alternativas descartadas por ahora

- **SQS + SNS en lugar de RabbitMQ:** más barato y sin servidor que mantener, pero obliga a
  reescribir el consumo de mensajes (la interfaz existe, la implementación no). Buen ejercicio
  para después.
- **Una instancia de RDS por servicio:** más fiel al "una base por servicio", pero triplica el costo.
- **Dominio propio y HTTPS en el balanceador:** requiere comprar o delegar un dominio.

## 8. Cambios de código esperados

Pocos y pequeños:

- Los servicios construyen hoy `DATABASE_URL` y `RABBITMQ_URL` completas en Compose. En ECS las
  contraseñas llegan como secretos separados: se arma la URL al arrancar (o se inyecta ya armada).
- Comprobar `amqps://` (TLS) con pika en Amazon MQ.
- Publicar el cliente con `VITE_API_URL` vacío (mismo origen).
- Dockerfile del cliente no hace falta: se sube `dist/` a S3.

## 9. Pasos y ramas

Cada paso es una rama, y **ningún `terraform apply` se ejecuta sin tu aprobación**.

| # | Rama | Qué se hace | ¿Cuesta? |
|---|---|---|---|
| 0 | — | Requisitos tuyos (sección 10) | No |
| 1 | `infra/aws-arranque` | Estado remoto de Terraform y alerta de presupuesto | Casi nada |
| 2 | `infra/aws-red-ecr` | Red (VPC), grupos de seguridad y repositorios ECR; subir las imágenes | Céntimos |
| 3 | `infra/aws-datos` | S3, RDS, Amazon MQ y secretos | **Sí** (RDS y MQ) |
| 4 | `infra/aws-servicios` | ECS, balanceador y los 7 servicios | **Sí** |
| 5 | `infra/aws-cliente` | S3 + CloudFront y subir el cliente | Poco |
| 6 | `docs/aws-resultados` | Prueba completa, `terraform destroy` y lo aprendido | — |

Estructura prevista (`infra/terraform/`): módulos `network`, `data`, `ecr`, `ecs` y `edge`, con
una carpeta por entorno.

## 10. Lo que necesito de ti

1. **Una cuenta de AWS** y un usuario con permisos de administración **que no sea el usuario raíz**
   (lo ideal: IAM Identity Center). Las credenciales las configuras **tú** en tu equipo; yo nunca
   las veo ni las escribo.
2. **Instalar** AWS CLI y Terraform (te doy los comandos).
3. **Elegir la región.** Recomendada: `us-east-1` (la más barata y con más servicios).
4. **Decidir** la opción de GPU (A o B) y si quieres dominio propio (por defecto, no).
5. Un **correo** para las alertas de presupuesto.

## 11. Seguridad del repositorio (es público)

- Nunca se sube el estado de Terraform (`*.tfstate`) ni `*.tfvars` con datos personales: ya se
  añaden al `.gitignore`.
- Los identificadores de cuenta, correos y contraseñas no van en el repositorio.
