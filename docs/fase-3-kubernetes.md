# Fase 3: Kubernetes en local con k3d

> Plan, todavía sin ejecutar. No cuesta dinero ni necesita cuenta de ninguna nube: todo corre en tu máquina.
> Las herramientas que hay que instalar se piden por separado antes de descargarlas.

## 1. Objetivo

Hacer funcionar **toda la plataforma dentro de un clúster de Kubernetes que vive en tu equipo**, para
aprender cómo Kubernetes ejecuta, conecta, reinicia y escala los servicios. El código de los servicios
**no cambia**: solo se escriben los archivos que le dicen a Kubernetes qué ejecutar.

Lo que se aprende, en orden: Pods y Deployments, Services, ConfigMaps y Secrets, almacenamiento
persistente, sondas de salud, Ingress, escalado manual y automático, y autorreparación.

## 2. Estado de tu equipo

| Cosa | Estado |
|---|---|
| Docker Desktop | Instalado. Tiene asignados unos **7,6 GB de RAM** y 16 CPU (el equipo tiene 15,6 GB) |
| `kubectl` | Ya instalado |
| `k3d` | Falta instalar |
| Helm / Kustomize | Falta Helm (opcional); Kustomize ya viene dentro de `kubectl` |
| `winget` y `choco` | Disponibles para instalar |

**Ojo con la memoria.** El clúster completo (PostgreSQL, RabbitMQ, MinIO, 7 servicios y el worker de
Transformers, que es el más pesado) debería caber en 7,6 GB si usamos un clúster pequeño y limitamos la
memoria de cada pieza. Si fuera justo, se sube el límite de Docker Desktop a 10 GB.

## 3. De Compose a Kubernetes

| Compose | Kubernetes |
|---|---|
| Un servicio | Un **Deployment** (qué ejecutar y cuántas copias) |
| Nombre del servicio como dirección (`http://datasets-service:8000`) | Un **Service**: da una dirección fija a las copias. **Se llaman igual**, así las variables de entorno no cambian |
| `environment:` | **ConfigMap** (valores normales) y **Secret** (contraseñas) |
| Volúmenes | **PersistentVolumeClaim**; PostgreSQL, RabbitMQ y MinIO pasan a **StatefulSet** |
| `depends_on` y healthcheck | Sondas **readiness** y **liveness** sobre `/health` |
| Puerto 8000 y servidor de desarrollo web | Un **Ingress** (la puerta de entrada del clúster) |
| `--scale training-worker=2` | `kubectl scale` o un **HorizontalPodAutoscaler** |
| `restart: on-failure` | Kubernetes reinicia solo los Pods caídos |

## 4. Arquitectura

```mermaid
flowchart TD
    U["Navegador"] --> IN["Ingress (ingress-nginx)<br/>localhost"]
    IN -->|"/"| C["client<br/>nginx con la web"]
    IN -->|"/datasets /jobs /models"| G["gateway"]
    subgraph K["Clúster k3d (namespace entrena)"]
        G --> D["datasets-service"]
        G --> T["training-service"]
        G --> I["inference-service"]
        W["training-worker"]
        WT["training-worker-transformers"]
        IC["inference-consumer"]
        PG[("PostgreSQL<br/>StatefulSet")]
        MQ{{"RabbitMQ<br/>StatefulSet"}}
        S3[("MinIO<br/>StatefulSet")]
    end
    D & T & I & IC & W & WT --> PG
    D & W & WT & I --> S3
    T & W & WT & IC --> MQ
```

## 5. Decisiones de diseño

1. **k3d con 1 servidor y 2 agentes.** Tres "máquinas" (en realidad contenedores de Docker) bastan para ver cómo
   se reparten los Pods entre nodos sin gastar demasiada memoria.
2. **ingress-nginx en lugar de Traefik**, que es el que trae k3s. Es el mismo que se usará en EKS, así lo
   aprendido se reutiliza en la fase 4. Para eso se crea el clúster con Traefik desactivado.
3. **Registro de imágenes local de k3d** (`k3d-registry.localhost:5000`). Se construye la imagen, se sube
   ahí y el clúster la baja, igual que se hará con Amazon ECR. Alternativa más simple: `k3d image import`.
4. **Kustomize, no Helm, para empezar.** Viene en `kubectl`, los archivos son YAML legibles y se aprende qué
   hace cada pieza. Se organiza como `base/` (común) y `overlays/local/` (lo de este entorno); en la fase 4
   se añade `overlays/aws/`. Helm queda como algo a explorar después.
5. **PostgreSQL, RabbitMQ y MinIO los escribimos nosotros** (StatefulSets sencillos), en vez de usar charts de
   terceros: es más trabajo, pero es donde más se aprende sobre almacenamiento. Son solo para desarrollo,
   como en Compose.
6. **El cliente web pasa a una imagen de nginx** (compilar con Node y servir los archivos). Así el Ingress lo
   sirve en `/` y la API en `/datasets`, `/jobs` y `/models` **desde el mismo origen: sin CORS**, igual que en
   el diseño de la fase 2. Esa imagen sirve también para Compose y AWS.
7. **Secretos:** un script los genera a partir de `infra/.env` y los crea con `kubectl`. No se suben al repositorio.
8. **La GPU queda fuera de esta fase.** Pasar la GPU de Docker Desktop a k3d exige imágenes especiales y es
   frágil en Windows. El worker de Transformers corre en **CPU**; la GPU real se retoma en la fase 4 con nodos
   de AWS. Si te interesa intentarlo en local, se deja como paso opcional al final.

## 6. Escalado y autorreparación (lo más interesante)

- **Escalado manual:** `kubectl scale deployment training-worker --replicas=3` y comprobar que los
  entrenamientos se reparten entre los tres workers.
- **HorizontalPodAutoscaler** para el gateway y la API de inferencia, según el uso de CPU (k3s ya trae
  `metrics-server`). Se prueba con una carga artificial.
- **Autorreparación:** borrar un Pod a propósito y ver cómo Kubernetes crea otro, y cómo el sistema sigue
  funcionando.
- **Actualización sin cortes:** cambiar la imagen de un servicio y ver el *rolling update*.
- **Opcional, el más ilustrativo:** [KEDA](https://keda.sh/), para escalar los workers según **cuántos
  entrenamientos hay en la cola de RabbitMQ**, no según la CPU. Es lo que de verdad pide un sistema de colas.

## 7. Pasos y ramas

| # | Rama | Qué se hace |
|---|---|---|
| 0 | — | Tú: instalar `k3d` (te doy el comando) |
| 1 | `infra/k3d-cluster` | Script del clúster (registro local, Traefik desactivado), ingress-nginx y script para borrarlo |
| 2 | `feat/client-imagen` | Dockerfile y configuración de nginx para la web; añadirla a Compose |
| 3 | `infra/k8s-datos` | Namespace, Secrets y StatefulSets de PostgreSQL, RabbitMQ y MinIO |
| 4 | `infra/k8s-servicios` | Deployments, Services y sondas de los 7 servicios; script para construir y subir imágenes |
| 5 | `infra/k8s-ingress` | Ingress y prueba completa desde el navegador |
| 6 | `infra/k8s-escalado` | HPA, escalado de workers, autorreparación y (opcional) KEDA |
| 7 | `docs/k8s-resultados` | Guía de comandos y lo aprendido |

Cada paso termina con la plataforma funcionando y se prueba antes de pasar al siguiente. Los pasos que
instalan algo en tu equipo (`k3d`, KEDA, ingress-nginx) se te consultan antes de descargarse.

## 8. Cómo sabremos que está terminada

- `kubectl get pods` muestra todo en `Running` y la web abre en `http://localhost`.
- Se sube un CSV, se entrena y se clasifica, igual que en Compose.
- Se escala un worker a 3 copias y los entrenamientos se reparten.
- Se borra un Pod y la plataforma se recupera sola.
- Todo el clúster se borra y se recrea con un par de comandos.

## 9. Qué pasa después con la fase 4

Casi todo se reutiliza en EKS: los Deployments, Services, probes, HPA e Ingress. Lo que cambia son los
`overlays`: PostgreSQL, RabbitMQ y MinIO se reemplazan por RDS, Amazon MQ y S3, y el Ingress apunta a un
balanceador de AWS. Por eso conviene escribir bien la parte común (`base/`) ahora.

## 10. Lo que necesito de ti

1. **Que esté bien el orden**: hacer esta fase antes que AWS.
2. **Instalar `k3d`** cuando lleguemos al paso 1 (un comando, unos 20 MB).
3. **Memoria de Docker Desktop**: si el clúster va justo, subirla a 10 GB (te guío).
4. **Decidir si quieres KEDA** (escalar por tamaño de la cola) como parte final de la fase.
