# Guion de la demo

Documento principal: `tecnm_cap12_residencia` (TecNM, cap. 12, Residencia Profesional). Para mostrar que generaliza: un PDF de otro dominio (por ejemplo `profeco_contrato_empeno`; **nada del dominio fiscal o de logística**, que es el de la prueba fuera de dominio).

## Antes de empezar (10 min)

1. PC y celular en la **misma red Wi-Fi**.
2. Backend: desde `backend/`, `.\scripts\serve.ps1` (arranca la API para la red y muestra las URLs). Comprueba `http://127.0.0.1:8000/health` (con `localhost` Windows tarda ~2 s por IPv6).
3. Si la PC comparte internet con el punto de acceso de Windows, conecta el celular a esa Wi-Fi: la PC es `192.168.137.1`. Si el celular no conecta, revisa que el firewall de Windows permita el puerto 8000 en red privada.
4. Celular: instala el APK (`.\gradlew assembleDebug` y `adb install -r app\build\outputs\apk\debug\app-debug.apk`). En **Ajustes** pulsa **Buscar la PC automáticamente** (o escribe `http://<IP de la PC>:8000`) y **Probar conexión**.
5. Extracción: usa Gemini **Lite con la caché** (versionada en `backend/data/cache/llm/`). Flash tiene solo 20 llamadas al día: resérvalo para una corrida final.

## Recorrido (≈ 5 min)

1. **Documentos:** sube el PDF del capítulo 12 desde el selector del sistema (equivale a `POST /documents`), o compártelo desde otra app con «Compartir → Sinapsia». Si el capítulo 12 ya está en la lista, **no lo vuelvas a subir** (duplica el documento): ábrelo, o usa «Procesar de nuevo» en su tarjeta. Los documentos del corpus «Sin procesar» también se procesan desde su menú ⋮ → «Procesar».
2. **Procesamiento:** muestra la barra de avance. Explica que la red neuronal clasifica cada oración y solo los fragmentos con contenido útil van a Gemini.
3. **Grafo:** abre el grafo; los colores son los tipos de nodo (regla, condición, proceso, entidad). Toca un nodo.
4. **Detalle:** enseña la evidencia (cita textual, documento y página) y **«Ver en el grafo»**; **acepta o rechaza** 3 relaciones. Todo lo que genera la IA entra como `PROPOSED`. Para muchas a la vez, el botón con insignia de la barra del grafo abre **Revisar propuestas**.
5. **Preguntas:** hazlas desde la pantalla del documento (menú ⋮ del grafo → «Preguntar sobre este documento»); la pestaña «Preguntas» busca en los 31 documentos. Las respuestas citan `[1]`, `[2]`…: toca un número para abrir «Fuentes» (título, página y cita). Salieron bien en `backend/reports/day5/ask_test.md`:
   - ¿Qué requisitos hay para iniciar la residencia profesional?
   - ¿Cuál es la duración de la residencia profesional?
   - ¿Qué debe entregar el residente al terminar el proyecto?
6. **Pregunta sin respuesta (a propósito):** «¿Qué pasa si el residente no acredita la residencia?». El sistema contesta «No encontré evidencia…» en vez de inventar.
7. **Otro dominio:** sube el segundo PDF y repite pasos 2-4 en pocos minutos.

## Plan B

- **Falla la red o el backend:** en **Ajustes** activa el **modo demo** (datos de la residencia, sin backend ni key). Recorre las mismas pantallas.
- **Falla Gemini o se acaba la cuota:** la caché en disco responde sin llamar a la API para lo ya procesado; reprocesar `tecnm_cap12_residencia` no gasta cuota. Las preguntas también pasan por la caché, pero el prompt cambió el 9 de dic. (citas numeradas): **haz una vez las tres preguntas del guion con la key antes de la demo** para llenarla, y confirma que `backend/data/cache/llm/` sigue bajo 20 MB.
- **Falla el celular:** corre la app en el emulador con `http://10.0.2.2:8000`.

## Qué decir si preguntan

- **Cuánto acierta la red:** F1 macro 0.548 en dominio y 0.512 fuera de dominio contra una revisión humana a ciegas de 180 oraciones; no alcanza las metas de 0.75 (`backend/reports/day7/RESULTS.md`). CONDITION es la clase más débil. Por eso todo entra como propuesta y se revisa a mano. Gemini Flash saca 0.666 y 0.740 en la misma prueba, y Claude 0.664 y 0.824: la red local no los supera, su ventaja es correr sin red, sin costo y sin cuota (`backend/reports/final/RESULTS.md`).
- **Por qué no se inventa nada:** cada relación guarda su cita y la cita se verifica contra el fragmento; sin cita verificada, no hay relación ni respuesta.

## Limitaciones del grafo de la demo

- Con Lite, el cap. 12 sale con 74 nodos y 58 relaciones; **74 % son `INVOLVES`** y 8 de 12 condiciones quedan sin relación (detalle en DECISIONS §7, «Paso de condiciones»). Si preguntan, es el modelo ligero ignorando la guía del prompt; la extracción con Flash queda por probar.
- Para la demo, enseña las relaciones `REQUIRES`/`TRIGGERS` («Requisitos para la acreditación», «Circunstancias especiales para cancelación de proyecto») además de las `INVOLVES`.

## Estado del ensayo

- Recorrido completo en el emulador (claro, oscuro) verificado el 8 de diciembre; capturas en `backend/reports/day8/app/`. El 9 de diciembre se volvió a recorrer Documentos, Grafo, Nodo → «Ver en el grafo» y Preguntas con citas tocables.
- Falta el ensayo en el **celular real** (misma red Wi-Fi).
