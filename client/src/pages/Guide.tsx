import { Link } from "react-router-dom";

export default function Guide() {
  return (
    <div className="guide">
      <h1>Guía paso a paso</h1>
      <p>
        Esta plataforma enseña a un programa a clasificar textos a partir de ejemplos tuyos. Por ejemplo:
        le muestras mensajes ya clasificados como <em>saludo</em>, <em>despedida</em> o <em>reclamo</em>, y
        después él clasifica solo los mensajes nuevos.
      </p>
      <p className="hint">
        El recorrido: <strong>preparar datos → subirlos → revisarlos → entrenar → usar el modelo</strong>.
      </p>

      <h2>Parte 1. Entrenar un modelo</h2>

      <section className="card">
        <h3>Paso 1. Prepara tus ejemplos</h3>
        <p>
          Necesitas un archivo CSV con dos columnas: el <strong>texto</strong> y su <strong>etiqueta</strong> (la
          respuesta correcta). Descarga la plantilla en <Link to="/datos">Datos</Link>, ábrela con Excel y escribe
          tus ejemplos.
        </p>
        <ul>
          <li>Escribe cada etiqueta <em>siempre igual</em>: "saludo" y "Saludo" cuentan como etiquetas distintas.</li>
          <li>Usa al menos <strong>2 etiquetas</strong> y, si puedes, unos <strong>10 ejemplos por etiqueta</strong> o más.</li>
          <li>Reparte los ejemplos de forma parecida entre etiquetas. Si una tiene 200 y otra 5, el modelo casi no aprende la pequeña.</li>
          <li>Guarda como <strong>CSV UTF-8</strong> para no perder tildes ni eñes.</li>
        </ul>
      </section>

      <section className="card">
        <h3>Paso 2. Sube el archivo</h3>
        <p>
          En <Link to="/datos">Datos</Link> elige el archivo y pulsa <strong>Subir</strong>. Si algo está mal (por
          ejemplo, una sola columna), la página te dice qué corregir.
        </p>
      </section>

      <section className="card">
        <h3>Paso 3. Revisa tus datos (opcional, pero recomendado)</h3>
        <p>
          En la lista de datos pulsa <strong>Revisar</strong>. Ahí puedes ver todas las filas y buscar texto, y:
        </p>
        <ul>
          <li><strong>Excluir</strong> filas que no quieres usar (marca la casilla y pulsa Excluir). Se pueden volver a incluir cuando quieras.</li>
          <li><strong>Corregir</strong> una celda con un clic, por ejemplo una etiqueta mal puesta. Aparece el valor original y puedes deshacer.</li>
        </ul>
        <p className="hint">
          Tu archivo original nunca cambia: las exclusiones y correcciones se guardan aparte. Cada entrenamiento
          recuerda con qué filas y correcciones se hizo.
        </p>
      </section>

      <section className="card">
        <h3>Paso 4. Pide el entrenamiento</h3>
        <p>
          Ve a <Link to="/entrenamientos">Entrenamientos</Link>. Elige tus datos, y la página propone qué columna
          es el texto y cuál la etiqueta (puedes cambiarlas). Después elige el algoritmo:
        </p>
        <ul>
          <li>
            <strong>Clásico</strong>: muy rápido (segundos) y funciona solo con el procesador. Es la mejor opción
            para empezar y para comparar.
          </li>
          <li>
            <strong>Transformer</strong>: más lento, pero entiende mejor el significado del texto, sobre todo en
            frases largas o con matices. Puede usar la <strong>tarjeta gráfica (GPU)</strong> si tu equipo la tiene y
            se levantó con GPU. "Automático" la usa si existe y, si no, usa el procesador (CPU).
          </li>
        </ul>
        <p>Pulsa <strong>Entrenar</strong>. No hace falta esperar en la pantalla: el trabajo corre en segundo plano.</p>
      </section>

      <section className="card">
        <h3>Paso 5. Sigue el estado</h3>
        <p>La lista de entrenamientos se actualiza sola. Cada uno pasa por estos estados:</p>
        <ul>
          <li><span className="badge queued">En cola</span> espera su turno.</li>
          <li><span className="badge running">Entrenando</span> está aprendiendo de tus ejemplos.</li>
          <li><span className="badge done">Terminado</span> el modelo está listo para usarse.</li>
          <li><span className="badge failed">Fallido</span> algo salió mal; debajo aparece el motivo (por ejemplo, "se necesitan al menos 2 etiquetas").</li>
        </ul>
      </section>

      <section className="card">
        <h3>Paso 6. Entiende los resultados</h3>
        <p>Al terminar verás dos porcentajes. Se calculan con cerca del 20 % de tus ejemplos, que se apartan y el modelo no ve al aprender:</p>
        <ul>
          <li><strong>Precisión</strong>: de cada 100 textos apartados, cuántos clasificó bien.</li>
          <li><strong>F1</strong>: parecido a la precisión, pero da el mismo peso a todas las etiquetas. Baja si el modelo falla en las etiquetas con pocos ejemplos.</li>
        </ul>
        <p className="hint">
          Con muy pocos datos (menos de 10 filas, o una etiqueta con un solo ejemplo) no se puede medir y verás "—".
          Un 100 % con pocos ejemplos repetitivos no significa que el modelo sea perfecto, solo que la prueba fue fácil.
        </p>
      </section>

      <h2>Parte 2. Usar el modelo</h2>

      <section className="card">
        <h3>Paso 7. Clasifica textos</h3>
        <p>
          Cuando un entrenamiento termina, pulsa <strong>Probar</strong> en su fila, o entra a{" "}
          <Link to="/clasificar">Clasificar</Link> y elige el modelo. Si no aparece, espera unos segundos: se
          registra solo.
        </p>
        <ol>
          <li>Escribe un texto nuevo, uno que no estaba en tus ejemplos.</li>
          <li>Pulsa <strong>Clasificar</strong>.</li>
          <li>Verás la etiqueta elegida y el porcentaje de cada una.</li>
        </ol>
        <p>
          Ese porcentaje es la <strong>confianza</strong>: qué tan seguro está el modelo. Si es baja, o dos etiquetas
          van casi igualadas, probablemente le faltan ejemplos parecidos a ese texto.
        </p>
        <p className="hint">Un modelo solo conoce las etiquetas con las que se entrenó. No puede inventar una nueva.</p>
        <p>
          <strong>¿Tienes una lista larga?</strong> En <Link to="/clasificar-archivo">Clasificar archivo</Link> subes un
          CSV con los textos y la columna de etiqueta vacía (hay una plantilla), y descargas el mismo archivo con cada
          texto clasificado y una columna <code>confianza_%</code>. Filtra por esa columna en Excel y revisa a mano las
          de menos de 60. Máximo 2.000 textos por archivo.
        </p>
      </section>

      <section className="card">
        <h3>Paso 8. Mejora el modelo</h3>
        <p>Si los resultados no te convencen, lo normal es repetir el ciclo:</p>
        <ol>
          <li>Revisa en <Link to="/datos">Datos</Link> las filas mal etiquetadas y corrígelas o exclúyelas.</li>
          <li>Añade más ejemplos de las etiquetas que más falla, subiendo un archivo nuevo.</li>
          <li>Entrena otra vez. Cada entrenamiento crea un <strong>modelo nuevo</strong>; los anteriores se conservan, así puedes comparar.</li>
          <li>Prueba el algoritmo Transformer si el Clásico se queda corto.</li>
        </ol>
      </section>

      <h2>Preguntas frecuentes</h2>
      <details>
        <summary>¿Cuánto tarda un entrenamiento?</summary>
        <p>El Clásico, segundos. El Transformer, desde un minuto con GPU hasta bastante más en CPU, según la cantidad de datos.</p>
      </details>
      <details>
        <summary>¿Puedo cerrar la página mientras entrena?</summary>
        <p>Sí. El entrenamiento sigue en segundo plano y al volver verás su estado.</p>
      </details>
      <details>
        <summary>¿Se borra mi archivo si lo excluyo o corrijo?</summary>
        <p>No. El CSV original se conserva intacto; solo se borra si pulsas Borrar en Datos.</p>
      </details>
      <details>
        <summary>El modelo se equivoca mucho, ¿qué hago?</summary>
        <p>Casi siempre es cuestión de datos: más ejemplos, mejor repartidos entre etiquetas y bien etiquetados. Revisa el paso 8.</p>
      </details>
    </div>
  );
}
