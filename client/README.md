# client

Interfaz web (React + Vite + TypeScript). Habla solo con el gateway.

| Pantalla | Qué hace |
|---|---|
| `/guia` | Guía paso a paso: entrenar y usar los modelos |
| `/datos` | Instrucciones y plantilla (`public/plantilla-datos.csv`), subir, listar y borrar CSV |
| `/datos/:id` | Ver las filas, buscar, excluirlas o volver a incluirlas, y corregir celdas con un clic |
| `/entrenamientos` | Elegir datos y columnas, entrenar y ver estados (se refresca solo) |
| `/clasificar` | Elegir un modelo, escribir un texto y ver la etiqueta y su confianza |
| `/clasificar-archivo` | Subir un CSV con textos y descargarlo clasificado (plantilla: `public/plantilla-clasificar.csv`) |

## Uso

Con el backend levantado (`infra/`):

```bash
npm install
npm run dev      # http://localhost:5173
npm test         # pruebas
npm run build    # revisa tipos y genera dist/
```

`VITE_API_URL` cambia la dirección del gateway (ver `.env.example`).
