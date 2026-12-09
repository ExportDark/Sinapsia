# Sinapsia: decisiones del proyecto

> **Este documento tiene prioridad sobre `PRODUCT_SPEC.md`** donde se contradigan.
> Si una decisión cambia, se actualiza aquí primero.

## 0. Contexto

- Proyecto de 7 días, con Claude Code. La prioridad es un flujo funcional de punta a punta.
- **Colaboradores.** El repo es público (https://github.com/ExportDark/Sinapsia) y ahora trabajan compañeros. ExportDark trabaja directo en `main`; los demás usan ramas `feature/...` y pull requests que ExportDark revisa (ver `CONTRIBUTING.md`). Todo cambio de decisión se propone en un PR que actualice este documento.
- **API key de Gemini.** El proyecto usa la cuenta de Gemini de ExportDark: cada colaborador recibe por mensaje privado una key personal y la guarda solo en su `backend/.env`. Nunca en el repo, chats de grupo ni capturas; si se expone, se revoca.
- Sinapsia debe **generalizar a cualquier dominio**: reglas de negocio, normativas, contratos, procedimientos. Lo académico es solo uno de los dominios de entrenamiento.
- Código e identificadores en inglés. Documentación y textos de la app en español.
- No crear módulos que el MVP no use.

## 1. Flujo general

```
PDF o texto pegado → limpieza → segmentación (oraciones + fragmentos)
→ embeddings (e5) → clasificador propio → filtro
→ extracción con Gemini → motor de conocimiento → SQLite + ChromaDB
→ API REST → app Android
```

- Los embeddings se generan **antes** de clasificar porque son la entrada de la red.
- Procesar un documento es un **job asíncrono** (hilo dedicado con cola FIFO desde el 10 dic.; antes FastAPI BackgroundTasks) con estado `pending | processing | done | error` y porcentaje de avance. La app consulta el estado.

## 2. Ingesta y segmentación

- Entradas del MVP: **PDF con texto seleccionable** y **texto pegado**. Fuera del MVP: PDFs escaneados (OCR), tablas, .docx.
- Extracción con PyMuPDF, conservando el número de página.
- Limpieza:
  - encabezados y pies repetidos (líneas que aparecen en ≥ 50 % de las páginas del documento);
  - números de página;
  - notas de reforma tipo `Párrafo reformado DOF 04-02-2004`, `Fracción adicionada DOF …`;
  - guiones de corte de palabra al final de línea.
- Segmentación en oraciones en español sin cortar en abreviaturas (`Art.`, `fracc.`, `No.`, `p. ej.`, `Lic.`, `Ing.`, etc.).
- **Listas**: si una frase termina en `:` y le siguen incisos (`a)`, `b)`, `I.`, `II.`, `1.`, `-`), cada inciso se convierte en una unidad `frase introductoria + inciso`, para que no pierda contexto. De la introducción se usa **solo la última oración**; si pasa de ~250 caracteres se corta en el límite de cláusula (después de `,`, `;` o `:`) más lejano que deje la cola dentro del tope, de modo que `list_intro` **empiece al inicio de una cláusula**, nunca a mitad de palabra ni por número de caracteres (una sola cláusula más larga que el tope se conserva entera), no el párrafo completo. La introducción usada se guarda en `sentences.list_intro`.
- Numerales como `12.4.1.7` se quitan del texto y se guardan como metadato `section_ref`.
- Fragmentos (chunks) para Gemini y RAG: oraciones consecutivas, ~800–1,200 caracteres, solapamiento de 1 oración.
- **Prefijo de artículo:** `Artículo 61.-`, `Art. 61.`, `ARTÍCULO 61` (con `Bis`, `Ter`, `76 BIS 1`…) se quitan del texto y van a `section_ref` normalizado (`Art. 61`), para que la red no aprenda "Artículo" como pista de clase. En minúsculas/mixto se exige terminador (`.`, `.-`, `–`, `:`) para no comerse "Artículo 5 de la Ley establece…". Los párrafos sin prefijo propio no heredan el artículo anterior.
- **Guiones de corte:** al final de línea se une solo si la palabra resultante aparece en otro lugar del documento o es una palabra española conocida (`wordfreq`, zipf ≥ 1.0); si no, se deja `A – B` (`Académico – siempre`).
- **Encabezados y pies repetidos:** además de ≥ 50 % de las páginas, se quitan líneas de borde de página repetidas en ≥ 3 páginas y las de **prefijo repetido** aunque cambie el final (texto antes del primer `:`, p. ej. `Procedimiento: …`; o las 3 primeras palabras si la línea está en mayúsculas, p. ej. `MANUAL DE PROCEDIMIENTOS …`), siempre en la misma posición relativa de la página.
- **Títulos:** los encabezados de título/capítulo/sección no son oraciones (no se etiquetan), pero **no se pierden**: se guardan como `section_title` (encabezados consecutivos unidos con ` / `) de las oraciones y fragmentos que les siguen, hasta el próximo grupo de encabezados. El `section_title` de un fragmento es el de su primera oración nueva (no la de solape).
- **Filtro de ruido:** una sola función `is_noise(text, *, is_list_unit=False) -> (bool, motivo)` (`app/services/ingestion/noise.py`), la misma en la preparación del dataset y en la inferencia. **Marca sin borrar** (`sentences.is_noise`, `noise_reason`). Criterios, en orden: `too_short` (una sola palabra; o menos de 4 palabras **sin verbo conjugado aparente o sin cierre**; no aplica a unidades de lista unidas; así `No procede.` y `Queda prohibido fumar.` no son ruido), `digits_symbols` (alta proporción de dígitos o símbolos), `table_row` (muchos tokens cortos o números sueltos) y `no_verb_no_closing` (sin cierre de oración y sin verbo conjugado aparente; la detección de verbo es generosa a propósito: ante la duda, no es ruido). Dos criterios más, solo para oraciones sueltas y sin verbo aparente (ni infinitivo): `form_remnant` (campo en blanco `____` o código de formato al inicio, como `FO-CON-02,` o `S/N`) y `title_only` (≥ 3 palabras de contenido, ≥ 80 % con mayúscula inicial: encabezados, glosarios de siglas, citas de fundamento y bloques de firmas). Comprobados contra la lista de reglas cortas y las unidades de lista del corpus: no tocan reglas ni pasos reales. El texto basura que aun así pase lo marca Gemini con `garbled` (§3). **Unidades de lista unidas:** se juzga solo el inciso (el texto tras `list_intro`) y solo por `digits_symbols`, `table_row` o `proper_names` (lista de nombres propios: una marca de entidad —`S.A.`, `A.C.`, `&`, sigla o código entre paréntesis—, sin verbo claro y ≥ 80 % de palabras con mayúscula inicial; un nombre sin marca, un requisito en Title Case o la definición de una sigla no son ruido). Un requisito, documento o paso (`Requisitos: Acta de nacimiento`) nunca es ruido por no tener verbo ni cierre. Los fragmentos conservan el texto completo (§15.1).

## 3. Clasificador (red neuronal propia)

**Unidad:** oración (o unidad de lista). **Clases (una por oración):** `RULE`, `CONDITION`, `PROCESS`, `EXCEPTION`, `OTHER`.

### Guía de etiquetado

| Clase | Qué es | Pistas típicas |
|---|---|---|
| RULE | Obligación, prohibición o permiso independiente | "deberá", "debe", "no podrá", "queda prohibido", "podrá", "es obligatorio" |
| CONDITION | Requisito o circunstancia que hace aplicable algo o que se exige para acceder a algo | "para … se requiere", "siempre que", "en caso de", "cuando", "debe contar con … para" |
| PROCESS | Paso, actividad o trámite: quién hace qué | "el departamento recibe", "se envía", "registra", "elabora", "turna" |
| EXCEPTION | Caso en que una regla no aplica o se modifica | "salvo", "excepto", "a menos que", "con excepción de", "no estará obligado cuando" |
| OTHER | Títulos, propósito, alcance, definiciones, texto introductorio, referencias | "el presente capítulo", "tiene por objeto", "se entiende por" |

**Desempate** (si una oración encaja en varias): `EXCEPTION > CONDITION > RULE > PROCESS > OTHER`.
Ejemplo: "Para solicitar la residencia, el estudiante debe haber aprobado el 80 % de los créditos" es `CONDITION` (requisito para acceder), aunque diga "debe".

**Aclaraciones** (piloto: acuerdo 80 %, kappa 0.726; ajustadas por el dueño tras la segunda ronda):
1. **Manda la cláusula principal.** Un arranque "cuando…", "si…", "tratándose de…" solo da contexto: la oración se clasifica por lo que se dice después (un deber → `RULE`, una actividad → `PROCESS`). Es `CONDITION` si lo principal es el requisito o la circunstancia misma: "se requiere… para…", "siempre que…", y todo **requisito para acceder u obtener algo** ("Para solicitar X, el interesado debe contar con…"), aunque lleve "debe".
   - `RULE`: "Cuando el huésped cancele con menos de 48 horas, el hotel retendrá la primera noche." · "Tratándose de menores de edad, el médico registrará el consentimiento del tutor."
   - `CONDITION`: "Para inscribirse al programa de becas, el solicitante debe contar con promedio mínimo de 8.5." · "Se requiere póliza vigente para solicitar el reembolso de gastos médicos."
2. **`EXCEPTION` exige una exclusión explícita** ("salvo", "excepto", "a menos que", "no aplica"). "Siempre y cuando" es `CONDITION`; "únicamente", "aun cuando" y "sin que ello afecte" no hacen una excepción.
   - `EXCEPTION`: "El reglamento aplica a todos los condóminos, excepto a los dueños de locales comerciales."
   - `CONDITION`: "El soporte técnico se prestará siempre y cuando el cliente tenga contrato vigente."
3. **Futuro normativo vs. paso.** En textos normativos (leyes, reglamentos, lineamientos, contratos) el futuro de indicativo expresa deber: "la Procuraduría admitirá las pruebas", "serán analizadas por el Comité" son `RULE`. `PROCESS` es la descripción de un paso, normalmente en presente o infinitivo, sobre todo en manuales de procedimientos: "Recibe la solicitud y la turna", "Registrar el trámite".
   - `RULE`: "El arrendador entregará el inmueble en condiciones de uso a más tardar en la fecha pactada." · "Las quejas serán atendidas por el comité de ética de la empresa."
   - `PROCESS`: "El analista recibe la solicitud y la turna al área de crédito." · "Registrar el expediente en el sistema y asignar un folio."
4. **Modificadores** como "previa aprobación de…" dentro de un paso no vuelven `CONDITION` a la oración.
5. **`OTHER` solo para lo que no aporta al grafo:** objetivos, alcances, referencias de flujo sin contenido ("Inicio", "Fin del procedimiento", "Regresa a la actividad 6", "Conector A"; los nodos de decisión de un flujo son `CONDITION`, aclaración 12), antecedentes y fragmentos cortados. Las competencias o responsabilidades ("Corresponde a la Dirección autorizar…", "X es responsable de…") son `PROCESS`, o `RULE` si llevan marca de deber. **Ante la duda entre `OTHER` y otra clase, elige la otra**, porque `OTHER` se filtra; esa duda se resuelve con las reglas 6 a 10.
   - `PROCESS`: "Corresponde a la Dirección de Sistemas autorizar las altas de usuarios." · "La gerencia de calidad es responsable de resguardar los registros de auditoría."
6. **Montos y valores.** Una norma con mecanismo o responsable (cómo, cuándo o quién fija o actualiza algo) es `RULE`; un enunciado que solo fija o informa un valor es `OTHER`, aunque esté en un transitorio.
   - `RULE`: "La Comisión fijará cada enero el monto de la cuota con base en la inflación del año anterior." · "El monto de la penalización se actualizará cada año conforme al índice de precios."
   - `OTHER`: "TERCERO.- La cuota de inscripción se actualiza para quedar en $1,850.00." · "La cuota mensual es de $1,250.00."
7. **Vigencia, entrada en vigor, derogaciones y publicación** son `OTHER`.
   - `OTHER`: "Se derogan las disposiciones que se opongan al presente reglamento." · "El presente acuerdo se publicará en el Diario Oficial y entrará en vigor el día siguiente."
8. **Principios abstractos y definiciones** ("se rige por los principios de…", "se entiende por…", "para efectos de…") son `OTHER`. Si una lista cuelga de una introducción de deber ("Son obligaciones del proveedor:", "deberá:"), cada inciso es `RULE`.
   - `OTHER`: "El servicio se rige por los principios de transparencia, equidad y mejora continua." · "Para efectos de este contrato, se entiende por equipo el bien descrito en el anexo."
   - `RULE`: "Son obligaciones del proveedor: Entregar la factura al cliente." · "El huésped deberá: Presentar una identificación vigente al registrarse."
9. **Permisos** ("podrá") **y compromisos** ("se comprometen a…") son `RULE`.
   - `RULE`: "Los socios podrán solicitar la devolución de sus aportaciones." · "Las partes se comprometen a mantener la confidencialidad de la información."
10. **Fragmentos cortados o que solo dicen una cifra** son `OTHER`.
    - `OTHER`: "equivalente a $3,200.00 mensuales." · "de conformidad con lo establecido en el."
11. **"Siempre que / siempre y cuando X, [efecto]".** Si la condición va al inicio y lo principal es un efecto o consecuencia (se aplicará, procederá, retendrá, se otorgará…), es `RULE` (aclaración 1). Es `CONDITION` cuando la condición cierra la oración como requisito para acceder a algo, o cuando lo principal es el requisito mismo. *Nota:* se formuló al etiquetar sintéticos y minadas; el set real se etiquetó con la guía `g6c9712d8` (sin esta aclaración explícita pero con el mismo criterio de la aclaración 1).
    - `RULE`: "Siempre que el producto presente defectos de fábrica, el proveedor sustituirá el artículo." · "Siempre y cuando el pago se realice en los primeros cinco días, se aplicará una bonificación."
    - `CONDITION`: "El reembolso procede siempre que el producto se devuelva sin uso." · "El soporte se prestará siempre y cuando el cliente tenga contrato vigente."
12. **Nodos de decisión de un flujo.** Los nodos de decisión de un flujo (afirmaciones o preguntas que bifurcan un procedimiento, como "¿Cumple con los requisitos?" o "La documentación es correcta") son `CONDITION`. Las referencias de flujo sin contenido ("Inicio", "Fin", "Conector A") son `OTHER`. *Nota:* se añadió el 3 de diciembre de 2026 a raíz de la auditoría ciega (`reports/day3/label_audit.md`): 17 de las 122 CONDITION reales eran nodos de decisión de diagramas de flujo de procedimientos administrativos y la guía no los cubría. Para el grafo, una condición que ramifica el flujo sí aporta.
    - `CONDITION`: "¿Cumple con los requisitos?" · "La documentación es correcta"
    - `OTHER`: "Inicio" · "Conector A"

**Texto basura (`garbled`).** Además de la clase, `label_batch` devuelve un booleano `garbled`: `true` si no se entiende la oración por estar cortada, incoherente o ser restos de tabla, formulario o diagrama. Las oraciones con `garbled = true` no entran a entrenamiento, validación ni prueba (se cuentan por documento); en su lugar llevan `OTHER`. Un texto truncado pero comprensible no es `garbled`.

### Modelo

- **Regla base (requisito de la materia):** el clasificador del sistema es una **red neuronal propia** (PyTorch). La regresión logística + banderas léxicas es solo el **baseline** del reporte, aunque gane en las métricas. Lo que decide la red: ver "Decisiones del día 3" más abajo.
- Entrada: embedding de `intfloat/multilingual-e5-small` (384 dims, congelado, normalizado, prefijo `passage: `) y, desde el día 3, las 17 banderas léxicas (401 números).
- Primera ronda: MLP `Linear(384→256) + ReLU + Dropout(0.3) → Linear(256→128) + ReLU + Dropout(0.3) → Linear(128→5)` (F1 macro 0.55 / dominio excluido 0.43; quedó como punto de partida).
- Entrenamiento: CrossEntropy con pesos por clase, Adam (lr 1e-3), early stopping por F1 macro en la partición de validación de cada pliegue (validación cruzada de 5 particiones, §4), semilla fija.
- **Baseline:** regresión logística (scikit-learn) sobre los mismos números (con y sin banderas).

### Resultados del día 3: rasgos léxicos y atención (primera ronda, 4 dominios)

Se compararon 18 configuraciones con los mismos pliegues sin fuga (§4) y con dominio excluido (entrenar sin un dominio real y evaluar en él), 3 semillas, pesos por clase, Adam y early stopping con el 10 % interno de las reales; los sintéticos solo entran al entrenamiento (peso 0, 0.3 o 1) y la evaluación usa solo reales. Detalle en `reports/day3/lexical_attention.md`; la primera ronda (sin banderas) en `reports/nn_report.md`.

- **Banderas léxicas** (`neural_network/lexical.py`): 17 banderas binarias con conectores generales del español (excepción: "salvo", "excepto", "a excepción de", "no será aplicable"…; requisito: "siempre que", "se requiere", "requisito", "cumplir con", arranques "cuando/si/en caso de"; deber y permiso: "deberá", "podrá", "queda prohibido", futuro en -rá; paso de proceso: verbo en presente al inicio, infinitivo al inicio, "se envía/registra…", conectores de secuencia). Se concatenan a los 384 números.
- **Resultado:** las banderas son lo que más mejora. Regresión logística: F1 macro CV 0.58 → **0.76** y dominio excluido 0.46 → **0.64**, con recall de EXCEPTION 0.95 (precisión 0.72) y de CONDITION 0.48 (F1 0.51). El MLP con banderas llega a 0.71 / 0.61; sin banderas el MLP queda en 0.55 / 0.43. La regresión logística supera al MLP en las dos versiones.
- **Atención sobre tokens** (estados por token de e5 congelado, estandarizados por dimensión, vector de consulta entrenable): 0.59 / 0.45 sin banderas y 0.60 / 0.48 con ellas (banderas antes de la capa final). No supera a la regresión logística con banderas. Sus pesos son casi uniformes (las palabras con más atención rara vez pasan de 10 %) y solo a veces recae en marcadores como "excepto" o "exceptuadas".
- **Sintéticos:** con banderas, peso 1 da el mejor F1 macro (0.758 / 0.637), peso 0.3 queda cerca (0.746 / 0.622) y peso 0 da el mejor recall de CONDITION (0.58) y el peor F1. El AUC real vs. sintético es ≈ 0.99 en todas las representaciones (también solo en EXCEPTION y solo en CONDITION): el estilo sintético se distingue casi perfectamente; no se inflan las métricas porque se evalúa solo con reales, pero la red puede aprender ese estilo.
- **Filtro:** con la mejor configuración, umbral 0.8 → 17.9 % de oraciones OTHER seguras con 1.8 % de fuga (útiles llamadas OTHER); 0.9 → 11.1 % y 0.5 %. Con 3 % de fuga permitido el umbral sale en 0.8 (primera ronda: 0.9). El ahorro es parecido al de la primera ronda.
- **Tiempo en CPU por oración:** ≈ 32 ms, casi todo de e5-small; las banderas 0.12 ms y la cabeza 0.2 ms.
- **Límites:** (1) las etiquetas de entrenamiento siguen una regla basada en marcadores (aclaración 2), así que las banderas reproducen en parte el criterio de Claude; la prueba revisada a mano es la referencia independiente. (2) Las banderas se diseñaron viendo las oraciones de los cuatro dominios reales, por lo que el dominio excluido es algo optimista; la prueba fuera de dominio (SAT) lo medirá de verdad. (3) CONDITION sigue débil (F1 0.51); 17 de sus 122 reales son nodos de decisión de diagramas de flujo cuya etiqueta es un hueco de la guía (`reports/day3/label_audit.md`).
- **Estado:** informativo. Es la primera ronda, con 4 dominios y las etiquetas sin auditar; el dueño decidió el rumbo (sección siguiente) y todo se vuelve a correr una sola vez sobre el dataset ampliado.

### Decisiones del día 3 (dueño): sobre el dataset ampliado

Se corren **una sola vez**, con el dataset ampliado (§4, §9), las etiquetas auditadas (punto 6) y los pliegues sin fuga reconstruidos. No se hace GPU por ahora (con estos volúmenes e5-small procesa todo el corpus en ~1 min y la red entrena en segundos en CPU); queda como opcional del día 7.

1. **Wide & Deep.** La parte lineal ve la entrada completa (384 de e5 + 17 banderas = 401), no solo las banderas, para que la red contenga a la regresión logística como caso particular. La parte profunda es un MLP sobre la misma entrada: oculta de 64 o 128, ReLU, dropout 0.3 o 0.5. `logits = lineal + MLP`.
2. **MLP regularizado.** Oculta de 64, weight decay 1e-4 y 1e-3, label smoothing 0.1.
3. **Ensamble.** Promedio de probabilidades de las 3 semillas de la mejor variante de red. Sin regresión logística en el ensamble.
4. **Criterio de selección.** Puntaje = promedio del F1 macro de validación cruzada y del F1 macro con dominio excluido (con los 5 dominios reales). Entre redes gana el mejor puntaje. Se reporta la diferencia contra LR + banderas; si la mejor red queda a más de 0.02 por debajo, se usa igual y se documenta. Para comparar con la primera ronda se reporta también el F1 con dominio excluido sobre los 4 dominios originales (0.637) y el recall de CONDITION (0.48).
5. **Peso de los sintéticos** (0 / 0.3 / 1) con el mismo criterio; si dos quedan a ≤ 0.01 de puntaje, el de menor peso.
6. **Auditoría.** Se aplican los cambios de `reports/day3/label_audit.md` que siguen la guía vigente: #4 → `OTHER`; #7, #10 y #85 → `RULE`; #73 → `OTHER`. Los nodos de decisión de flujo se quedan como `CONDITION` (aclaración 12, §3), igual que #19. Los cambios viven en `data/labels/audit_day3.jsonl` y se aplican al cargar las etiquetas; los JSONL de Claude no se reescriben. Se reporta cuántas etiquetas cambiaron por clase.
7. **Filtro a nivel de fragmento.** Un fragmento va a Gemini si al menos una de sus oraciones no es ruido ni `OTHER` con probabilidad ≥ umbral; `sent_to_llm = false` solo si todas lo son. Umbral inicial 0.8, recalculado con la red elegida; la fuga de fragmentos debe ser ≤ 2 %, si no se sube de 0.05 en 0.05 hasta cumplir.
8. **Modelo final.** Se reentrena la red elegida con todo y se guarda como `trained_models/classifier_v1.pt` con metadatos (configuración, umbral, banderas y su versión, hash de la guía, modelo de embeddings, semillas). LR + banderas se guarda también como baseline. El filtro se integra al pipeline de ingesta (`classify_document`).
9. **`reports/day3/RESULTS.md`.** Tabla final; la atención como resultado negativo (pesos casi uniformes, posiblemente porque los tokens de e5 ya llevan el contexto de toda la oración); el AUC de 0.99 entre reales y sintéticos; y la advertencia de que las banderas reproducen parte del criterio de etiquetado, por lo que la medida independiente es la prueba revisada a mano.

### Resultados del día 3: dataset ampliado y clasificador final (3 de diciembre de 2026)

Detalle y tablas en `reports/day3/RESULTS.md`. Dataset: 3,393 oraciones reales de 5 dominios (el dominio `standards` suma 4 NOM) más los sintéticos; 5 etiquetas cambiadas por la auditoría (CONDITION −4, RULE +3, OTHER +2, EXCEPTION −1).

- **Búsqueda** (24 configuraciones, 3 semillas, 5 pliegues y dominio excluido sobre 5 dominios): ninguna variante nueva supera al MLP de la primera ronda. Puntaje (CV + dominio excluido)/2: LR + banderas 0.666 (peso 1) / 0.658 (peso 0); MLP 256-128 con peso 1 **0.656**; MLP regularizado 0.652; Wide & Deep 0.648. Todo dentro de 0.02 de LR + banderas.
- **Modelo elegido:** ensamble de 3 semillas de `mlp_lex_syn1.0` (MLP 401→256→128→5, sintéticos con peso 1, 25 épocas = mediana de la mejor época en validación cruzada), en `trained_models/classifier_v1.pt`. Baseline en `trained_models/baseline_logreg_lex.joblib`. El MLP de la primera ronda cuenta como candidato; no estaba en la lista de variantes nuevas pero compite con el mismo criterio.
- **Cifras del ensamble:** F1 macro CV 0.730; con dominio excluido 0.622 sobre los 4 dominios originales (la referencia de la primera ronda, LR + banderas con peso 1 y dataset anterior, era 0.637) y 0.595 sobre los 5; recall de CONDITION 0.51 (antes 0.48). Por dominio excluido: academic 0.70, administrative 0.66, legal 0.60, commerce 0.53, standards 0.49. **Ampliar el dataset no mejoró la generalización a un dominio no visto.**
- **Pruebas** (etiquetas de Claude; la revisión humana sigue pendiente): en dominio (TecNM cap. 12) F1 macro 0.664; fuera de dominio (SAT) 0.420. **No se cumplen las metas de §12** (≥ 0.75 en dominio; ≤ ~10 puntos de caída fuera de dominio): la caída es de 24 puntos.
- **Filtro por fragmento:** umbral **0.80** con fuga de 0.18 % (2 de 1,125 fragmentos con oración útil) y 8.1 % de fragmentos omitidos sobre los fragmentos de entrenamiento (probabilidad fuera de muestra). En los documentos de prueba se omite 0 % (TecNM cap. 12) y ≈ 2 % (SAT). El ahorro es chico.
- **Pliegues:** con el umbral de casi duplicado en 0.95 (sin fuga) un grupo de 1,158 oraciones queda en un solo pliegue (1,271 oraciones contra ≈ 530 en los demás). Con 0.96 hay 2.3 % de filas con vecino en otro pliegue; se mantuvo 0.95.
- **Atención:** resultado negativo (pesos casi uniformes; posiblemente los tokens de e5 ya llevan el contexto de toda la oración). Sintéticos: AUC ≈ 0.99 contra reales. Las banderas reproducen parte del criterio de etiquetado: la medida independiente es la prueba revisada a mano (0 de 180 etiquetas revisadas).
- **Hipótesis sin probar:** escalar la entrada de la red (los 384 valores de e5 normalizado son pequeños frente a las banderas 0/1) podría acercarla a LR; no se corrió porque quedaba fuera de la lista acordada.
- **Decidido (día 4):** cuando un fragmento pasa el filtro se envía completo a Gemini, con la clase predicha de cada oración como pista (§15.1).

### Decisiones del día 7 (dueño): ronda de mejora del clasificador

Reabre la búsqueda del día 3 (que se corrió «una sola vez») porque no se cumplieron las metas de §12 (F1 macro 0.730 CV, 0.595 con dominio excluido, 0.664 en dominio y 0.420 fuera de dominio con las etiquetas de Claude por lotes). Palancas, en este orden, todas con el **mismo criterio de selección del día 3** (puntaje = (F1 CV + F1 con dominio excluido de 5)/2, mismos pliegues, semillas 42-44, evaluación solo con reales); las pruebas se miran **una sola vez al final**, no para elegir:

1. **Verdad de la prueba:** revisión de Claude a ciegas (§4, «Cambio»). Línea base: `classifier_v1.pt` contra esa revisión, antes de cambiar nada.
2. **Limpieza de etiquetas:** candidatas = oraciones con p(etiqueta) < 0.15 y otra clase con p ≥ 0.6 en las probabilidades fuera de muestra de la red y de LR. Claude las vuelve a etiquetar a ciegas con la guía vigente; solo cambia la etiqueta si la nueva difiere de la anterior y se justifica con una aclaración. Los cambios van a `data/labels/audit_day7.jsonl` (se aplican al cargar, igual que `audit_day3.jsonl`; los JSONL de Claude no se reescriben). La mejora de CV por limpieza se reporta aparte: infla CV en parte.
3. **Cabeza:** estandarizar la entrada de e5 (hipótesis pendiente del día 3; el escalador se ajusta solo con la parte de entrenamiento de cada pliegue) y sesgos por clase en los logits que maximizan el F1 macro de las probabilidades fuera de muestra de CV, validados sin cambios en dominio excluido.
4. **Contexto** (`neural_network/context.py`, igual en entrenamiento e inferencia): oraciones vecinas, introducción de lista y perfil de banderas del documento. Neutral al dominio.
5. **Encoder del clasificador:** `multilingual-e5-base` (y `-large` solo si base mejora). RAG, fusión y segunda pasada siguen con e5-small (sus umbrales 0.92/0.80 están calibrados para él). Los pliegues no cambian.
6. **Modelo final** `trained_models/classifier_v2.pt` (v1 se conserva), con metadatos de encoder, escalador, contexto y sesgos; umbral del filtro recalculado (fuga ≤ 2 %). Resultados en `reports/day7/RESULTS.md`, incluidos los que no ayuden.

### Decisiones del día 8 (dueño): criterio para seguir entrenando y dos rondas cortas

- **API congelada como v1** (aprobada el 8 de diciembre de 2026).
- **Diagnóstico:** la red solo filtra fragmentos y da pistas de clase a Gemini; el grafo lo arma Gemini. El filtro con `classifier_v2.pt` ya cumple (fuga 0.00 %, 13.7 % omitidos). Contra la revisión humana, v2 saca F1 macro 0.548 en dominio y 0.512 fuera; las etiquetas de Claude por lotes (el maestro) sacan 0.664 en dominio, así que la meta de 0.75 (§12) está por encima del techo de las etiquetas de entrenamiento. Con 80 oraciones en dominio, ±0.03 es ruido.
- **Criterio de paro (cada ronda):** tope de medio día; un cambio se queda solo si sube ≥ 0.02 el puntaje de selección del día 3 (promedio de F1 macro de CV y con dominio excluido de 5; mismos pliegues, semillas 42-44, solo reales) frente a v2 (0.716 con una semilla, 0.720 con el ensamble) y la fuga del filtro sigue ≤ 2 %. La prueba **no** se usa para elegir ni para ajustar la guía o las etiquetas de train: se mira una vez al final. Lo que no ayude se documenta igual.
- **Ronda A (técnica):** estandarizar la entrada (escalador ajustado solo con el entrenamiento de cada pliegue), sesgos por clase en los logits (buscados sobre las probabilidades fuera de muestra de CV y validados sin cambios en dominio excluido) y contexto de oraciones vecinas (`neural_network/context.py`). Cada una por separado y acumulada. Si pasa el criterio: `classifier_v3.pt` (v2 se conserva).
- **Resultado de la ronda A (8 de diciembre de 2026):** ninguna palanca pasa el criterio; estandarizar la entrada baja el puntaje 0.051, el contexto 0.019 y los sesgos por clase lo suben solo 0.002 (`reports/day8/RESULTS.md`). `classifier_v2.pt` se queda y no hay v3 por esta vía.
- **Resultado de la ronda B (8 de diciembre de 2026):** el dueño etiquetó las 150 oraciones; difieren de Claude en 56 (kappa 0.503). Con las correcciones aplicadas el puntaje del ensamble sube 0.003 (0.7225 contra 0.7199): no pasa el criterio, `classifier_v2.pt` se queda (`reports/day8/RESULTS.md`). Las correcciones quedan en el dataset.
- **Ronda B (etiquetas del dueño):** el dueño etiqueta a ciegas ~150 oraciones reales de **train** (no de prueba; ~60 CONDITION y ~90 en las fronteras RULE/OTHER y RULE/PROCESS, elegidas por margen pequeño en las probabilidades fuera de muestra), con la guía del §3. Los cambios se guardan en `data/labels/audit_day8.jsonl` (se aplica al cargar, como `audit_day3` y `audit_day7`; los JSONL de Claude no se reescriben). Se reporta el acuerdo humano/Claude en esas oraciones.
- **Ronda C (etiquetas del dueño, más robusta; 8 de diciembre de 2026, dueño):** la ronda B movió +0.003 con 150 oraciones, todas dudosas, sin forma de saber cuánto ruido hay en el resto. La ronda C es de ~450 oraciones reales de **train**, a ciegas, sin repetir las ya vistas, con seis ingredientes: (1) **60 al azar** (muestra de control: la tasa de desacuerdo con Claude en ellas estima el ruido de etiquetas de todo train, con intervalo de Wilson al 95 %); (2) **60 donde la red y Claude discrepan con la red muy segura** (p ≥ 0.7; candidatas a error de etiqueta); (3) **dudas por clase:** 80 CONDITION, 40 EXCEPTION (que la ronda B no cubrió); (4) **fronteras** RULE/OTHER (50), RULE/PROCESS (50) y PROCESS/OTHER (40); (5) **40 del dominio `standards`**, el más difícil; (6) **30 repetidas de la ronda B** para medir la consistencia del propio dueño (kappa intra-evaluador; no generan cambios). El archivo no distingue grupos y se puede entregar por partes (las vacías se saltan). Los cambios van a `data/labels/audit_day8c.jsonl` (una oración en un solo archivo de auditoría). **Se mide igual que antes** (criterio de +0.02, mismos pliegues, solo reales) **y además** las probabilidades fuera de muestra de v2 y del reentrenamiento contra las etiquetas del dueño en las oraciones revisadas (esas oraciones no entraron al entrenamiento de su pliegue). Si el kappa intra-evaluador es bajo, el techo está en el criterio de las clases y no en el maestro, y se documenta en vez de seguir entrenando.
- **Resultado parcial de la ronda C (8 de diciembre de 2026):** el dueño contestó las primeras 150 de 450 (el archivo se entrega de arriba hacia abajo, y por eso va mezclado). Cambian 23 etiquetas (`audit_day8c.jsonl`). Hallazgos: (a) el dueño coincide consigo mismo en 10 de 10 repetidas; (b) en la muestra de control, 3 de 16 difieren (19 %, intervalo 7–43 %: aún muy ancho); (c) **`standards` coincide solo en 4 de 10** y casi todos los cambios son **fragmentos nominales de listas** (`ü …`, `¾ …`, `o …`) que Claude marcó RULE y el dueño OTHER (o CONDITION/PROCESS), un error sistemático del maestro; (d) contra el dueño, en las oraciones nuevas Claude acierta 83.6 % y la red v2 fuera de muestra 69.3 % (muestra sesgada hacia las dudosas). **Corrección:** las probabilidades fuera de muestra de las rondas C y D son las de v2 (`storage/oof_day7/`); la ronda B se eligió con `storage/oof/` (día 3, v1, e5-small) por error de ruta, así que sus oraciones eran «dudosas» para v1.
- **Ronda D (8 de diciembre de 2026, dueño):** ~600 oraciones nuevas (sin repetir las de B y C) que van contra lo que halló la C: 100 de control (para estrechar el intervalo del ruido), 100 de `standards`, 24 fragmentos nominales de lista (el máximo que quedaba libre), 100 de «Claude dice RULE y la red está segura de CONDITION u OTHER», 80 donde la red discrepa muy segura, y dudas de CONDITION (60), EXCEPTION (40), PROCESS/OTHER (40) y RULE/PROCESS (40); 20 repetidas. Orden por prioridad intercalada: cualquier tramo del principio ya es una muestra balanceada. Los cambios van a `data/labels/audit_day8d.jsonl`. Si la tasa de desacuerdo en `list_items` y `standards` se confirma alta, se evalúa una **regla determinista** para esos fragmentos nominales, en lugar de depender solo de etiquetas manuales.
- **Resultado de las rondas C y D (8 de diciembre de 2026):** el dueño contestó 150 de 450 (C) y 150 de 604 (D), 300 en total; cambian 23 + 53 etiquetas. El puntaje del ensamble sube de 0.720 (v2) a 0.733 y 0.735 (+0.015): **no pasa el criterio de +0.02, `classifier_v2.pt` se queda y no hay v3**. Contra la revisión humana de la prueba, un candidato con todas las correcciones sacaría +0.011 / +0.007 (informativo, sin usarlo para elegir). La muestra de control da un ruido de etiquetas en train de 12 % (5 de 41); lo malo se concentra en `standards` y en los elementos nominales de listas que Claude marca RULE. Una regla por glifo de lista solo tocaría 43 oraciones: descartada. **Decisión de cierre:** no se piden más rondas de etiquetas; el techo del clasificador no se mueve con 300 etiquetas más (detalle en `reports/day8/RESULTS.md`). Las correcciones quedan aplicadas al dataset.

### Uso dentro del sistema

- **Ruido (§2):** las oraciones con `is_noise` no pasan por la red: en inferencia se tratan como `OTHER` (`sent_to_llm = false`). No se etiquetan con Gemini ni entran a entrenamiento, validación o prueba.
- **Filtro (a nivel de fragmento):** a Gemini se le envía un fragmento si al menos una de sus oraciones **no** es ruido ni `OTHER` con probabilidad ≥ umbral (0.8 inicial; la fuga debe ser ≤ 2 %, punto 7 de "Decisiones del día 3"). Solo se omiten (`chunks.sent_to_llm = false`) los fragmentos donde **todas** las oraciones son ruido u `OTHER` seguras. Así los montos y vigencias siguen llegando como contexto de la regla vecina.
- **Pista:** la clase predicha se incluye en el prompt de extracción.
- Así, en un dominio desconocido el sistema solo pierde ahorro, nunca reglas.

## 4. Dataset

### Real (fuentes oficiales, ver §9)

- Etiquetado por **destilación con Claude como maestro** (proyecto a $0, sin facturación): Claude etiqueta **todo el train** con la guía del §3, en **lotes de 100**, releyendo la guía al inicio de cada lote, y guarda cada lote al terminarlo (reanudable). `label_source = claude`, con la versión de la guía (hash de `GUIDE`) en cada registro; marca `garbled` igual que lo hacía Gemini. **Por qué:** Flash gratis da solo 20 solicitudes por día (≈ 4 días solo para etiquetar). Antes de empezar se validó al maestro: Claude vuelve a etiquetar las 70 oraciones de validación (50 nuevas + 20 de excepción) y se mide el acuerdo contra Flash (**≥ 90 %** para continuar). Las 350 etiquetas que alcanzó a hacer Flash se conservan aparte (`flash_real_labels.jsonl`) solo para reportar el acuerdo Claude vs. Flash; todo train queda con un solo maestro.
- Máximo **~800 oraciones por dominio** (muestreo estratificado por documento) para que ningún dominio domine. **Documentos nuevos (día 3):** en un dominio que ya está en el tope, las fuentes nuevas no suman: **reemplazan parte de la muestra** para diversificar, manteniendo ≤ 800; en un dominio por debajo del tope (`academic`, 422) suman hasta el tope. **Muestreo estable:** la cuota por documento no cambia; dentro de cada documento se toman primero las oraciones ya etiquetadas y se rellena con un azar propio del documento (semilla + id de la fuente), así agregar un documento no rebaraja los demás ni tira etiquetas hechas.
- **Reales minadas (clases escasas):** EXCEPTION y CONDITION casi no aparecen en los documentos, así que el train real se complementa con oraciones que **quedaron fuera por el tope** (limpias, sin ruido, deduplicadas, sin textos de la prueba) y que contienen marcadores de excepción ("salvo", "excepto", "a menos que", "con excepción de", "no estará obligado", "no será aplicable", "no aplica", "exceptuad…") o de requisito ("para … deberá/debe/se requiere", "siempre que", "siempre y cuando", "requisito", "cumplir con"); máximo ~150 por dominio. Las etiqueta Claude con la guía vigente (incluida la regla "Siempre que X, [efecto]" = `RULE`) y entran a train con `label_source = claude_mined`. **Por qué:** que la red no aprenda el estilo sintético en lugar de la clase.
- Solo oraciones **sin ruido** (`is_noise = false`, §2): las marcadas no se etiquetan ni entran al dataset.
- **Duplicados:** antes de cualquier muestreo se deduplica por texto normalizado (minúsculas, sin acentos, espacios colapsados; `app/services/ingestion/dedup.py`). Si un texto está en `test_in` o `test_out`, se quita de train; entre splits de prueba gana `test_in`. Nada se borra de SQLite.
- **Listas repetitivas:** al muestrear (train y prueba) se toman **como máximo 3 unidades de lista por misma frase introductoria** (`list_intro`, dentro del mismo documento), al azar con la semilla fija. Las demás no se borran: solo quedan fuera del muestreo. Caso típico: la lista de empresas de `profeco_acuerdo_nacional_consumidores`. La función es `cap_list_units` (`app/services/ingestion/sampling.py`).

### Sintético

- ~1,500 oraciones generadas por Gemini en ~15 sectores: banca, seguros, salud, RR. HH., e-commerce, telecomunicaciones, TI y seguridad, manufactura y calidad, inmobiliario, educación, trámites de gobierno, restaurantes, energía, condominios, turismo y hotelería.
- **Prohibido** generar sintéticos de logística, paquetería, transporte de carga o temas fiscales: es el dominio reservado para la prueba fuera de dominio.
- Completar hasta **≥ 300 ejemplos por clase** en entrenamiento.
- Marcar `label_source = synthetic`.
- **Generación** con `GEMINI_MODEL_GENERATE` (Lite). Cuántos por clase se decide con la distribución de las reales ya etiquetadas (objetivo ≥ 300 por clase en train). El **filtro de consistencia lo hace Claude** (no Flash): se conservan solo las que Claude etiqueta con la clase pedida y sin `garbled`.

### Prueba (revisada a mano por el usuario)

- **En dominio (`test_in`)**: **todas** las oraciones sin ruido de TecNM cap. 12 Residencia Profesional (no se muestrea; el documento es corto).
- **Fuera de dominio (`test_out`)**: **100** oraciones sin ruido de SAT Carta Porte, muestreo estratificado usando la etiqueta de **Claude**: hasta ~20 por clase (completar con lo disponible).
- Las oraciones con ruido nunca entran a la prueba.
- **Revisión a ciegas:** el usuario etiqueta en un CSV (`id, split, domain, page, text, human_label, notes`) **sin ninguna etiqueta de modelo**, con `REVIEW_GUIDE.md`. `human_label` es la verdad de la prueba.
- **Cambio (7 de diciembre de 2026, dueño):** el dueño no revisa a mano; la revisión de las 180 oraciones la hizo **Claude, a ciegas** (sin ver la etiqueta por lotes ni ninguna predicción, solo el CSV y la guía del §3) y quedó en `human_label` con `notes = claude_review`. **Advertencia:** es el mismo maestro que etiquetó train, así que las cifras sobre esta prueba son más optimistas que con una revisión humana; el acuerdo Claude (lotes) vs. Claude (revisión) que reporta `final_report.py` mide su consistencia, no su exactitud. La revisión humana sigue siendo opcional y, si se hace, reemplaza estas etiquetas.
- **Cambio (8 de diciembre de 2026, dueño):** el dueño etiquetó las 180 oraciones a mano en `backend/data/review/REVISION_MANUAL.md` (a ciegas: sin las etiquetas de Claude) y esas etiquetas reemplazaron a las de Claude en `human_label` (`notes = human_review`). Difieren 27 de 180 (15 %); `final_report.py` da kappa Claude (lotes) vs. humano de 0.618 en dominio y 0.804 fuera de dominio. Las cifras del día 7 contra la revisión de Claude (`reports/day7/baseline_v1_claude_review/`) quedan como historial; la referencia vigente es la humana.
- **Referencia Gemini:** cuando haya cuota de Flash, esas ~180 oraciones se etiquetan con `GEMINI_MODEL_LABEL` en lotes de 100 (2 llamadas), solo para la comparación red vs. Gemini (§12).
- Los documentos de prueba **nunca** entran al entrenamiento ni a los sintéticos.

### Splits y formato

- **Validación cruzada de 5 particiones sin fuga** sobre las oraciones **reales** de entrenamiento (`claude` + `claude_mined`): `StratifiedGroupKFold` (estratificada por clase, semilla fija) con **grupos** que juntan ventanas de 25 oraciones consecutivas del mismo documento, ítems de la misma introducción de lista y casi duplicados (coseno e5 ≥ 0.95), para que nada parecido a lo evaluado esté en el entrenamiento (con folds solo estratificados, 28.7 % de las filas tenían un casi duplicado en otro fold; con grupos, 0 %). Cada oración real lleva su `fold` (0-4), que asigna `scripts/make_folds.py` después de los embeddings. **Por qué:** con tan pocos ejemplos reales de CONDITION y EXCEPTION, un val fijo (15 %) deja 6-11 por clase y no sirve para elegir modelo. En cada pliegue, entrenamiento = 4 particiones reales + **todos** los sintéticos; evaluación = la partición restante, **solo reales**. Los sintéticos nunca entran a la evaluación. El **modelo final** se entrena con todo.
- JSONL con: `id, text, label, label_source (claude|claude_mined|human|synthetic), domain, doc_id, page, section_ref, split, fold`.
- **Modelo final:** después de reportar métricas, se reentrena con todo (incluidos los dominios de prueba) y se guarda aparte. Se reportan ambos.

## 5. Modelo de lenguaje (Gemini)

- Interfaz `LLMProvider`; implementación `GeminiProvider` con el SDK oficial `google-genai`.
- Variables en `backend/.env`: `GEMINI_API_KEY`, y un modelo por tarea: `GEMINI_MODEL_LABEL` (etiquetado y validación; `gemini-3.5-flash`), `GEMINI_MODEL_GENERATE` (sintéticos; `gemini-3.5-flash-lite`) y `GEMINI_MODEL` (por defecto para lo demás: extracción, relaciones, RAG). El etiquetado completo usa solo `GEMINI_MODEL_LABEL`, sin mezclar modelos. Nunca en código, logs ni en la app.
- **Cuota de Flash (plan gratuito: 20 solicitudes por día, se reinicia a las 00:00 del Pacífico):** se reserva para (1) la referencia de la prueba, (2) la extracción de los documentos de la demo y (3) la demo. El desarrollo de la extracción y del RAG se hace con Lite (`GEMINI_MODEL`) y la caché en disco.
- **Cuota diaria:** los procesos largos guardan un checkpoint en disco. Si el 429 persiste (cuota agotada), guardan el avance, se detienen e informan cuándo se reinicia la cuota; al volver a correr, siguen donde quedaron.
- Salida estructurada con esquema JSON, validada con Pydantic. Reintentos con backoff ante 429 y errores transitorios.
- Límite de peticiones por minuto configurable.
- **Caché en disco** por hash de (modelo + prompt): reprocesar no gasta cuota.
- Prompts neutrales al dominio, con ejemplos de varios sectores.
- Tareas: `label_batch`, `generate_synthetic`, `extract_chunk`, `relate_pair`, `answer_question`.

## 6. Ontología

### Nodos

`DOCUMENT`, `RULE`, `CONDITION`, `PROCESS`, `ENTITY` (actores, áreas, sistemas, conceptos), `EXCEPTION`.

Cada elemento: `id, type, name, normalized_name, description, attributes, aliases, evidences`.
`attributes` es un diccionario libre para datos concretos del dominio: montos, plazos, umbrales, unidades (p. ej. `{"plazo": "30 días hábiles"}`).

### Relaciones (7)

| Relación | Significado | Origen → Destino permitido |
|---|---|---|
| REQUIRES | A necesita B para ocurrir | PROCESS, RULE → CONDITION, PROCESS |
| CONSTRAINS | Una regla limita algo | RULE → PROCESS, ENTITY, CONDITION |
| TRIGGERS | Una condición o evento inicia un proceso | CONDITION, PROCESS → PROCESS |
| EXCEPTION_TO | Una excepción modifica una regla o requisito | EXCEPTION → RULE, CONDITION |
| INVOLVES | Algo involucra a un actor | PROCESS, RULE, EXCEPTION → ENTITY |
| PART_OF | Un elemento forma parte de otro | PROCESS → PROCESS; ENTITY → ENTITY |
| PRECEDES | Un paso va antes que otro | PROCESS → PROCESS |

Cada relación guarda: `explanation`, `evidence` (cita textual, chunk_id, documento, página), `confidence`, `origin` (`chunk | cross_chunk`) y `status` (`PROPOSED | ACCEPTED | REJECTED`).

La tabla de tipos permitidos es inicial; se ajusta si los datos lo piden.

**Uso de `INVOLVES` (7 de diciembre de 2026, dueño):** en el cap. 12 el 69 % de las relaciones salía `INVOLVES` porque bastaba con mencionar a un actor. Ahora el prompt de extracción la reserva para cuando el actor **ejecuta** algo o es **responsable** de ello, y pide preferir `REQUIRES`, `CONSTRAINS`, `TRIGGERS`, `EXCEPTION_TO` o `PRECEDES` cuando el texto los indique. Lleva 2 ejemplos más.

**Confianza (7 de diciembre de 2026, dueño):** el modelo ya no la da (autoevaluación poco fiable). La calcula el motor a partir de la evidencia: `confianza = Q × (0.7 + 0.3 × (1 − 1/n))`, con `n` el número de evidencias distintas de la relación y `Q` la similitud media (rapidfuzz `partial_ratio` / 100, en [0, 1]) de la cita de cada evidencia contra el texto de su fragmento. Con una evidencia literal vale 0.70; con dos, 0.85; con tres, 0.90; tiende a 1.0. Se recalcula cada vez que la relación gana una evidencia. Vale igual para `chunk` y `cross_chunk`.

## 7. Motor de conocimiento

- **Verificación de evidencia:** la cita debe existir en el fragmento (comparación normalizada: minúsculas, sin acentos, espacios colapsados; similitud difusa ≥ 0.9 con rapidfuzz). Si no, se descarta y se cuenta.
- **Validación de tipos** con la tabla del §6.
- **Fusión de nodos:** mismo tipo y (`normalized_name` igual, **o** coseno ≥ 0.92 entre embeddings de nombre + descripción **y** compatibilidad léxica) → un solo nodo; se conservan alias y todas las evidencias. Umbral configurable.
  - **Compatibilidad léxica (7 de diciembre de 2026, dueño):** al menos el 60 % de las palabras con contenido del nombre más corto (sin artículos ni preposiciones, comparadas por sus 5 primeras letras para absorber género y número) deben aparecer en el otro nombre, o en un alias del nodo. Se prueban los candidatos por coseno descendente y se fusiona con el primero que cumple ambas condiciones.
  - **Por qué:** el coseno de e5 sobre nombres cortos es poco selectivo (cargos y roles distintos salen a 0.90–0.96). Sobre 40 pares etiquetados a mano del grafo del día 4, el coseno ≥ 0.92 solo dejaba pasar 5 de 20 fusiones malas, y subirlo a 0.95 aún dejaba 1 y perdía 8 de 20 buenas; con el coseno en 0.92 más la compatibilidad léxica quedan 0 malas de 20 y 11 de 20 buenas. Se prefiere un duplicado inofensivo a una fusión errónea que mezcla evidencias.
  - **Límite conocido:** las palabras vacías son las del español; sinónimos sin palabras en común ("Estudiante" y "Residente") ya no se fusionan.
- **Segunda pasada entre fragmentos:** pares de nodos de fragmentos distintos con coseno ≥ 0.80 (top-k por nodo, tope total de pares); Gemini decide si hay relación y de qué tipo, con evidencia de ambos lados.
- **Paso de condiciones (8 de diciembre de 2026, día 8):** tras la segunda pasada, cada nodo `CONDITION` que sigue sin ninguna relación se empareja con los nodos `PROCESS`, `RULE` o `EXCEPTION` de su propio fragmento (hasta 8 por condición, el más cercano por coseno primero, tope de 100 pares) y el modelo decide, citando ambos lados (misma tabla y mismo formato que la segunda pasada, con una guía que recuerda que una condición suele ser `REQUIRES` o `TRIGGERS`). Mismas comprobaciones: las dos citas deben estar en el fragmento y el tipo debe ser válido. Si el tipo solo es válido en la dirección contraria (p. ej. `REQUIRES` va de `PROCESS` a `CONDITION`), se corrige la orientación y se cuenta (`relations_direction_fixed`); si no encaja en ninguna, se descarta. La relación nace con `origin = chunk`. **Por qué:** con Lite, el cap. 12 dejaba 11 de 12 condiciones sin relación porque el modelo ignora la guía de la extracción.
  - **Resultado en el cap. 12 (Lite, 2 iteraciones, tope acordado):** +4 relaciones con cita verificada (3 `REQUIRES`, 1 `TRIGGERS`); quedan 10 condiciones sin relación. `INVOLVES` baja de 100 % a 83 % de las relaciones, lejos de la meta de 50 %. Las condiciones que quedan son requisitos autocontenidos («tener aprobado el 80 % de créditos») sin un nodo del fragmento al que la ontología permita unirlas. **No se sigue ajustando**: se documenta como limitación; falta probar la extracción con Flash cuando haya cuota.
- **Paso de estructura (8 de diciembre de 2026, día 8):** cuarto paso, igual que el de condiciones pero sobre los pares de nodos **no `ENTITY`** del mismo fragmento que todavía no tienen relación y cuyos tipos admiten alguna (hasta 150 pares, el más cercano por coseno primero). Es donde la ontología permite `PRECEDES`, `TRIGGERS`, `REQUIRES`, `CONSTRAINS` o `PART_OF`; entre un proceso o regla y una entidad solo cabe `INVOLVES`, y por eso la extracción la acumula. Guía propia (`STRUCTURE_GUIDE`: relación más específica, pasos en secuencia → `PRECEDES`/`TRIGGERS`, con un ejemplo de salud), mismas comprobaciones y misma orientación corregida que el paso de condiciones.
  - **Resultado en el cap. 12 (Lite, 2 iteraciones, tope acordado):** de 52 a 58 relaciones (6 creadas por este paso; con la primera guía fueron 3). Reparto final: `INVOLVES` 43, `REQUIRES` 5, `CONSTRAINS` 4, `PART_OF` 3, `PRECEDES` 2, `TRIGGERS` 1. **`INVOLVES` sigue en 74 % (la meta era < 50 %)** y 8 de 12 condiciones siguen sin relación. Lite devuelve `related=false` en 92 de 98 pares aun con ejemplo; no se sigue ajustando el prompt. Pendiente: repetir con Flash completo (`GEMINI_MODEL=gemini-3.5-flash python scripts/day4_e2e.py --source tecnm_cap12_residencia`) cuando haya cuota (se restablece el 9 de dic. 00:00 hora del Pacífico).
  - **App:** como la mayoría de las relaciones de un procedimiento es «quién participa», la pantalla del grafo oculta por defecto las `INVOLVES` y los nodos que se quedan sin ningún vínculo; un chip «Ver también actores (N)» las muestra. Así lo primero que se ve es la estructura (pasos, requisitos, límites). No cambia el backend ni los datos.
- **Fine-tuning del codificador (día 8, experimento):** `scripts/finetune_encoder.py` entrena e5-small completo (codificador + cabeza de 5 clases + cabeza binaria «útil/otro», label smoothing, mismo protocolo de 5 folds CV + LODO, solo oraciones reales). **Condiciones de paso fijadas antes de medir:** (a) exactitud: puntaje (CV + LODO)/2 ≥ +0.02 sobre `classifier_v2` (0.7155 con una semilla), o (b) eficiencia: dentro de −0.01 del puntaje de v2 y ≥ 5× más rápido (v2 125 ms/oración en CPU). En ambos casos, fuga del filtro ≤ 2 % y sin usar la prueba para elegir. Resultados en `reports/day8ft/`. `classifier_v2.pt` no se toca hasta que se cumpla una.
- **La similitud nunca crea una relación por sí sola.**
- Todo lo generado por IA entra como `PROPOSED`.

## 8. Consultas

- **RAG:** embedding de `query: <pregunta>` → top-k fragmentos de ChromaDB + nodos vinculados y sus vecinos a 1 salto → Gemini responde solo con ese contexto. **Citas numeradas (9 dic.):** el texto de la respuesta nunca nombra archivos ni páginas; marca cada dato con `[1]`, `[2]`… y las fuentes viajan aparte en `references`, en el mismo orden (la referencia `k` es la `[k]`), una por fragmento, con una cita literal corta (~160 caracteres) verificada contra su fragmento. Antes la respuesta llevaba `[documento, p. N]` en línea y con documentos de título largo o varias fuentes se volvía ilegible. En la app las fuentes van plegadas («Fuentes (N)»; cada una con título en una línea y página, y la cita se despliega al tocarla). Si no hay evidencia, lo dice.
- **Estructurales:** recorrido del grafo (BFS con profundidad configurable) para "qué depende de esto" y "qué se afecta si cambia esto".
  - **Dirección** (propuesta del día 5, a validar por el dueño): en las 7 relaciones el origen actúa sobre el destino o lo necesita, así que `dependents` sigue las relaciones que **llegan** al nodo (quien lo requiere, sus partes, los procesos que involucran a un actor) y `affected` las que **salen** (lo que limita, dispara, modifica o precede).
  - No se recorren las relaciones `REJECTED`; las `PROPOSED` sí, porque casi todo el grafo empieza así.
  - Profundidad por defecto 2, máximo 5. Cada nodo aparece una vez, con su distancia mínima, el camino de ids y el tipo de la última relación.

## 9. Fuentes de datos

Todas públicas y oficiales. Si una URL falla, **no se buscan sustitutos sin preguntar**.

### Entrenamiento: académico (TecNM, Manual de Lineamientos 2015)

| id | URL |
|---|---|
| tecnm_cap05_evaluacion | https://ocotlan.tecnm.mx/Navegacion/Calidad/Manual_de_Lineamientos/Manual_de_Lineamientos_TecNM%20Capitulo%205%20Ev%20y%20Acr%20de%20Asignaturas.pdf |
| tecnm_cap08_movilidad | https://ocotlan.tecnm.mx/Navegacion/Calidad/Manual_de_Lineamientos/Manual_de_Lineamientos_TecNM%20Capitulo%208%20Movilidad.pdf |
| tecnm_cap16_distancia | https://ocotlan.tecnm.mx/Navegacion/Calidad/Manual_de_Lineamientos/Manual_de_Lineamientos_TecNM%20Capitulo%2016%20Educacion%20a%20Distancia.pdf |
| tecnm_cap19_especialidades | https://ocotlan.tecnm.mx/Navegacion/Calidad/Manual_de_Lineamientos/Manual_de_Lineamientos_TecNM%20Capitulo%2019%20Especialidades.pdf |
| tecnm_cap20_investigacion | https://ocotlan.tecnm.mx/Navegacion/Calidad/Manual_de_Lineamientos/Manual_de_Lineamientos_TecNM%20Capitulo%2020%20Investigacion%20Educativa.pdf |

### Entrenamiento: leyes (Cámara de Diputados, texto vigente)

| id | URL | Nota |
|---|---|---|
| ley_lfpc | https://www.diputados.gob.mx/LeyesBiblio/pdf/LFPC.pdf | Ley Federal de Protección al Consumidor |
| ley_lft_titulo3 | https://www.diputados.gob.mx/LeyesBiblio/pdf/LFT.pdf | Usar solo el Título Tercero (Condiciones de trabajo) |

Si alguna URL de leyes no responde, el enlace "TEXTO VIGENTE" está en https://www.diputados.gob.mx/LeyesBiblio/index.htm (preguntar antes de usarlo).

### Entrenamiento: contratos y comercio (PROFECO, publicados en el DOF)

| id | URL |
|---|---|
| profeco_contrato_empeno | https://www.gob.mx/cms/uploads/attachment/file/315290/ACUERDO_por_el_que_la_Profeco_da_a_conocer_el_modelo_de_contrato_de_adhesion_de_mutuo_con_interes_y_garantia_prendaria__prestamo__para_casas_de_empe_o.pdf |
| profeco_etica_ecommerce | https://www.gob.mx/cms/uploads/attachment/file/621262/Acuerdo_por_el_que_se_emite_el_Codigo_de_Etica_en_materia_de_Comercio_Electronico.pdf |
| profeco_distintivo_digital | https://www.gob.mx/cms/uploads/attachment/file/621261/Acuerdo_por_el_que_se_dan_a_conocer_los_lineamientos_para_la_solicitud__uso_y_registro_del_Distintivo_Digital_Profeco.pdf |
| profeco_acuerdo_nacional_consumidores | https://www.gob.mx/cms/uploads/attachment/file/661703/039_Acuerdo_Nacional_para_la_Proteccio_n_de_los_Derechos_de_los_Consumidores_.pdf |

### Entrenamiento: procedimientos administrativos

| id | URL |
|---|---|
| se_tramites_pago | https://economia.gob.mx/files/gobmx/dgrh/normasinternas/docs/SE-NIA-RRFF-0001.pdf |
| se_ingreso_personal | https://www.economia.gob.mx/files/gobmx/dgrh/normasinternas/docs/SE-NIA-NSA-RRHH-0002.pdf |
| fonacot_recursos_materiales | https://fonacot.gob.mx/SIPOT-I/MPP%20RECURSOS%20MATERIALES%20Y%20SERVICIOS%20GENERALES.pdf |

### Entrenamiento: ampliación del día 3 (URLs verificadas y aprobadas por el dueño el 3 de diciembre de 2026)

Dominio `standards` (normas oficiales mexicanas de salud y seguridad laboral; sin transporte ni energía):

| id | URL |
|---|---|
| nom035_stps_2018 | https://platiica.economia.gob.mx/wp-content/uploads/sites/2/PDF_Normas_Publicas/NOM-035-STPS-2018.pdf |
| nom004_ssa3_2012 | https://www.gob.mx/cms/uploads/attachment/file/512094/NOM-004-SSA3-2012.pdf |
| nom251_ssa1_2009 | https://www.gob.mx/cms/uploads/attachment/file/130964/NOM-251.pdf |
| nom030_stps_2009 | https://www.gob.mx/cms/uploads/attachment/file/138735/NOM-030-STPS-2009.pdf |

Dominio `academic` (UNAM, Oficina del Abogado General):

| id | URL |
|---|---|
| unam_reglamento_inscripciones | https://www.abogadogeneral.unam.mx/sites/default/files/archivos/48-ReglamentoGeneralInscripciones_rem38_021220.pdf |
| unam_reglamento_examenes | https://www.abogadogeneral.unam.mx/sites/default/files/archivos/LegUniv/29-ReglamentoGeneralExamenes_UNAM_210425.pdf |

Dominio `administrative` (manuales de procedimientos, Normateca del INEGI):

| id | URL |
|---|---|
| inegi_mp_2011 | https://sc.inegi.org.mx/repositorioNormateca/MP_05Oct11.pdf |
| inegi_mp_2014 | https://sc.inegi.org.mx/repositorioNormateca/MP_28Ene14.pdf |

### Prueba en dominio (y documento de la demo)

| id | URL |
|---|---|
| tecnm_cap12_residencia | https://ocotlan.tecnm.mx/Navegacion/Calidad/Manual_de_Lineamientos/Manual_de_Lineamientos_TecNM%20Capitulo%2012%20Residencia%20Profesional.pdf |

### Prueba fuera de dominio (logística y fiscal, SAT Carta Porte)

| id | URL |
|---|---|
| sat_cartaporte_faq_maritimo | https://www.sat.gob.mx/minisitio/CartaPorte/documentos/PreguntasFrecuentes_Maritimo.pdf |
| sat_cartaporte_faq_aereo | https://www.sat.gob.mx/minisitio/CartaPorte/documentos/PreguntasFrecuentes_Aereo.pdf |
| sat_cartaporte_infografias | https://www.sat.gob.mx/minisitio/CartaPorte/documentos/0NCartaPorte.pdf con N de 1 a 9 (opcional; las que existan) |

## 10. API (borrador)

| Método | Ruta | Uso |
|---|---|---|
| GET | /health | Estado del servicio |
| POST | /documents | Subir PDF; crea job |
| POST | /documents/text | Pegar texto; crea job |
| GET | /documents | Lista de documentos |
| GET | /documents/{id} | Detalle y estadísticas |
| GET | /jobs/{id} | Estado y avance del procesamiento |
| GET | /graph?document_id= | Nodos y aristas en formato Cytoscape |
| GET | /nodes/{id} | Nodo con atributos, evidencias y relaciones |
| GET | /nodes/{id}/impact | Recorrido de dependientes y afectados |
| GET | /relations/{id} | Relación con evidencia |
| PATCH | /relations/{id} | Cambiar estado (ACCEPTED / REJECTED) |
| POST | /ask | Pregunta → respuesta con referencias |
| GET | /nodes?q= | Búsqueda de nodos por nombre o alias (9 dic.) |
| POST | /documents/{id}/relations/review | Aceptar o rechazar en lote las relaciones de un documento (9 dic.) |

El contrato final vive en `docs/API_CONTRACT.md`.

## 11. App Android

- Kotlin + Jetpack Compose + Retrofit.
- Pantallas: Documentos (subir PDF o pegar texto), Procesamiento (avance), Grafo, Detalle (evidencia y aceptar/rechazar), Preguntas (chat con referencias).
- Grafo con **Cytoscape.js dentro de un WebView**, empaquetado como asset local (sin CDN). Un puente JS → Kotlin abre el detalle al tocar un nodo.
- URL del backend configurable: `10.0.2.2` en emulador, IP de la red local en celular.

### App autónoma, sin backend (descartada el 8 de diciembre de 2026)

- Se construyó y verificó en el emulador una app que hacía todo en el celular, pero el dueño la descartó el mismo día: **el backend en la PC es el único modo de procesamiento**. El código, los modelos ONNX y los scripts de exportación se borraron del repo. La API key vive solo en `backend/.env`; nunca en la app.
- Complementos de la API que usa la app (8 dic.): `GET /documents` devuelve `job_id`, `job_error`, `nodes` y `relations`; `PATCH /relations/{id}` acepta `PROPOSED` para deshacer una revisión; el impacto de un nodo (`GET /nodes/{id}/impact`) se muestra en el detalle del nodo y en el grafo. Historial de preguntas: solo en el celular (`filesDir`, hasta 100 mensajes por ámbito).
- Ampliaciones del 9 dic. (la API sigue siendo v1; son endpoints nuevos y filtros opcionales, sin romper nada): `GET /nodes?q=` (búsqueda por nombre o alias), `GET /graph?status=&min_confidence=` (filtra solo relaciones), `POST /documents/{id}/relations/review` (revisión en lote; una persona decide) y `retry` también para documentos del corpus (su PDF está en `data/raw/<split>/<dominio>/<source_id>.pdf`). En la app: las citas `[n]` abren «Fuentes» con esa fuente marcada, «Ver en el grafo» desde el detalle del nodo, compartir un PDF o texto hacia Sinapsia (`ACTION_SEND`) y las preguntas viven en la aplicación, no en la pantalla (salir de Preguntas no cancela la respuesta en curso). Auditoría del 10 dic. (decisiones nuevas del dueño): **los jobs corren en un hilo dedicado con cola FIFO** (antes `BackgroundTasks`, que ocupaba hilos de la API mientras esperaban el candado; esto reemplaza «sin cola»); **reintentar conserva las revisiones humanas** (se reaplican por pareja de nodos y tipo; reemplaza «no conservar»); verificación de citas más estricta (una cita más larga que su fragmento, con otra negación o de menos de 8 caracteres no se acepta; las 255 evidencias del grafo actual siguen pasando); un lote que el modelo no responde con un JSON válido se pide otra vez con el error y luego por mitades, y solo falla el documento si no se extrajo nada; tope de 500 páginas por PDF; CORS vacío por defecto y token opcional `API_TOKEN`. Pantallas anchas (≥ 600 dp, por ejemplo el celular de lado): las pestañas pasan a una barra lateral y el grafo oculta sus contadores y la pista para ganar altura. «Revisar propuestas» con un documento usa `POST /documents/{id}/relations/review` (una llamada); sin documento sigue un `PATCH` por relación. Robustez: SQLite en WAL con espera larga, límite de RPM compartido por modelo, timeout de 90 s a Gemini y de 20 s a la API (90 s solo en preguntas y subida de PDF).
- La app se conecta a la PC por la **misma red Wi-Fi** (IP local) o por el **punto de acceso de Windows** (la PC queda en `192.168.137.1`). La API debe escuchar en `0.0.0.0` y el firewall permitir el puerto 8000; `backend/scripts/serve.ps1` imprime las URLs y el comando de la regla. En Ajustes, «Buscar la PC automáticamente» prueba `GET /health` en la URL guardada, la puerta de enlace, `192.168.137.1` y la subred.

## 12. Evaluación y criterios de éxito

- Clasificador: accuracy, precision, recall y F1 por clase; F1 macro; matriz de confusión.
- **En dominio vs. fuera de dominio.**
- **Red vs. regresión logística vs. Gemini** (Flash, etiquetas de referencia) sobre el conjunto revisado a mano: F1, tiempo por oración, costo. Además, acuerdo Claude (maestro) vs. Flash en las oraciones que ambos etiquetaron.
- **Selección de la red (§3, "Decisiones del día 3"):** puntaje = promedio del F1 macro de validación cruzada y del F1 macro con dominio excluido; se reporta la diferencia contra LR + banderas (si la red queda a más de 0.02, se usa igual y se documenta) y el F1 con dominio excluido con los 4 dominios originales (referencia 0.637) y con todos, más el recall de CONDITION (referencia 0.48).
- **Fuga del filtro:** fragmentos con al menos una oración útil (no `OTHER`) que el filtro omitiría, sobre los fragmentos con al menos una útil. Meta ≤ 2 %.
- **Curva de aprendizaje** con 25 / 50 / 75 / 100 % de los datos.
- **Ahorro del filtro:** % de oraciones que no se enviaron a Gemini.
- **Extracción:** % de relaciones descartadas por cita inexistente; revisión manual de una muestra.
- Salidas en `reports/` (JSON + gráficas PNG).
- Metas orientativas: F1 macro ≥ 0.75 en dominio; fuera de dominio no más de ~10 puntos abajo; toda respuesta con referencia.

## 13. Roadmap (7 días)

1. **Base:** docs, CLAUDE.md, esqueleto del backend, descarga y verificación de fuentes, ingesta y segmentación, SQLite.
2. **Dataset:** etiquetado con Gemini, sintéticos, selección de la prueba (el usuario revisa ~200), embeddings y ChromaDB.
3. **Red neuronal:** MLP y baseline, métricas, curva de aprendizaje, en/fuera de dominio, comparación con Gemini, integración como filtro con umbral.
4. **Extracción y motor:** extracción estructurada con atributos, verificación de evidencia, fusión, validación de tipos, segunda pasada, jobs asíncronos.
5. **Consultas y cierre del backend:** RAG con referencias, recorridos del grafo, endpoints de grafo y validación. API congelada. Inicio de la app Android.
6. **App Android:** todas las pantallas.
7. **Integración:** pruebas en celular, ensayo de la demo, reporte de métricas, README.

## 14. Fuera de alcance

PDFs escaneados, tablas, .docx, detección de contradicciones, actualización automática del grafo, entrenamiento continuo, multiusuario, integración con otros sistemas.

## 15. Resoluciones de huecos (día 1)

Huecos detectados al preparar la base y la decisión tomada. Si alguna se contradice con los resultados, se cambia aquí primero.

1. **Filtro por fragmento, extracción por fragmento completo** (cambiado el 3 de diciembre de 2026, día 4; antes: "solo las oraciones no filtradas"). El filtro decide por fragmento (§3, punto 7 de "Decisiones del día 3"): si `chunks.sent_to_llm = false`, el fragmento no se envía. Si pasa, se envía **completo**, con cada oración numerada y su clase predicha como pista (las de ruido van como `OTHER`), para que montos, plazos y vigencias lleguen como contexto de la regla vecina. La cita se verifica contra el texto completo del fragmento. RAG usa el mismo fragmento completo. **Por qué:** quitar oraciones `OTHER` deja reglas sin sus valores concretos y la diferencia de costo es chica (el filtro solo omite ≈ 8 % de fragmentos).
2. **Nodo DOCUMENT.** Gemini no lo extrae. Es la fila de `documents`; el vínculo con los nodos va por las evidencias. `/graph` puede pintarlo como nodo raíz sintético.
3. **Estado de validación.** En el MVP solo las relaciones tienen `status`; los nodos no.
4. **Clases y relaciones.** Manda este documento sobre la spec: ENTITY es solo tipo de nodo (no clase del clasificador); CONCEPT se absorbe en ENTITY; las 8 relaciones de la spec se sustituyen por las 7 del §6.
5. **Valores de `domain`.** Reales: `academic`, `legal`, `commerce`, `administrative` y, desde el día 3, `standards` (normas oficiales mexicanas de salud y seguridad laboral; sin transporte ni energía). Sintéticos: el nombre del sector (`banking`, `insurance`, …). Prueba fuera de dominio: `logistics_tax`. El tope de ~800 oraciones aplica a cada dominio real.
6. **Evidencias.** Tabla `evidences` 1‑N, para nodos y relaciones; una relación `cross_chunk` guarda una evidencia por cada lado.
7. **Rutas en disco** (relativas a `backend/`): `data/raw` (PDFs descargados), `data/uploads`, `data/cache/llm`, `storage/sqlite`, `storage/chroma`, `storage/embeddings` (`sentences.npy` + `sentences_index.json`, regenerables con `scripts/build_embeddings.py`; `tokens.npy`, `tokens_mask.npy` y `tokens_ids.npy` con los estados por token en float16, con `scripts/build_token_embeddings.py`), `datasets/`, `trained_models/`, `reports/`.
8. **Acceso a SQLite.** SQLAlchemy 2.x con `create_all`; sin Alembic.
9. **ChromaDB.** Dos colecciones, `chunks` y `nodes`, espacio coseno, embeddings calculados por nosotros (no por Chroma).
10. **API.** `POST /documents` y `POST /documents/text` devuelven `{document_id, job_id}`. Errores en el formato de FastAPI (`{"detail": ...}`). `document_id` es opcional en `/graph` (sin él, grafo completo). Tamaño máximo de PDF: 20 MB. Texto pegado: máximo 2 MB en UTF-8 (413 si pasa); título: máximo 300 caracteres (422). (Aprobado por el dueño el 3 de diciembre de 2026.) **Reintentar y borrar** (aprobado el 3 de diciembre de 2026): `POST /documents/{id}/retry` vuelve a procesar el documento con su fuente guardada (`data/uploads/<id>.pdf`, o `<id>.txt` para el texto pegado, que desde ahora también se guarda); 409 si su último job sigue `pending` o `processing`, o si no hay fuente guardada. `DELETE /documents/{id}` borra el documento, sus oraciones, fragmentos, jobs y evidencias, los nodos y relaciones que se quedan sin evidencia, sus vectores en Chroma y el archivo subido; 409 mientras se procesa cualquier documento (el grafo es compartido). **Sin autenticación** en el MVP: la API se usa en la red local de la demo (decisión del dueño).
11. **CSV de prueba.** Columnas `id, domain, text, gemini_label, human_label`, para poder unirlo de vuelta al JSONL.
12. **Configuración.** `GEMINI_MODEL`, `GEMINI_MODEL_LABEL` y `GEMINI_MODEL_GENERATE` los elige el usuario en `.env` (ejemplos: `gemini-3.5-flash-lite`, `gemini-3.5-flash`; `gemini-2.5-flash` ya no está disponible para cuentas nuevas); `GEMINI_RPM=10` por defecto.
13. **Métricas vs. modelo final.** Las métricas reportadas salen siempre del modelo entrenado sin los dominios de prueba. El reentrenamiento con todo solo produce el modelo que se usa en la app.
14. **Detalles de la ingesta (día 1).**
    - Los PDFs se guardan en `data/raw/<split>/<domain>/<id>.pdf` con `split` ∈ `train | test_in | test_out` y `domain` según el punto 5; `data/sources.yaml` es la lista de fuentes y `data/raw/manifest.json` el registro de lo descargado.
    - El recorte de documentos (LFT, Título Tercero) se declara en `sources.yaml` con `section: {start, end}` (regex entre encabezados); el PDF se guarda completo y el recorte ocurre al ingerir. Si el encabezado inicial no existe, la ingesta falla en voz alta.
    - Los encabezados de capítulo/título/sección no son oraciones; su texto se conserva como `section_title` (§2). Un subtítulo de una línea pegado a un encabezado forma parte del mismo grupo.
    - Cada oración guarda `is_list_unit` (frase introductoria + inciso) para poder auditar las listas; no alimenta al clasificador.
    - Una oración conserva la página donde empieza su párrafo. `section_ref` guarda el numeral de varios niveles (`12.4.1.7`) o el artículo propio (`Art. 61`); el prefijo sale del texto (§2).
    - Limitaciones conocidas del MVP: tablas y diagramas de flujo salen como oraciones cortas/ruidosas (las tablas están fuera de alcance) y el filtro de ruido solo las marca; un compuesto que justo se cortó en el guion (`teórico-` / `práctico`) queda como `teórico – práctico`.
