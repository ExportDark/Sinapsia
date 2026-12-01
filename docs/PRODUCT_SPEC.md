SINAPSIA

Plataforma inteligente para el análisis y conexión de conocimiento

Documento de planteamiento y especificación inicial del proyecto

---

1. Información general

Nombre del proyecto: Sinapsia

Tipo de proyecto: Desarrollo de software con inteligencia artificial y aprendizaje automático.

Enfoque: Procesamiento de lenguaje natural, redes neuronales, recuperación de información y grafos de conocimiento.

Plataforma: Aplicación móvil Android con un backend de procesamiento inteligente.

Tecnologías principales:

- Python.
- PyTorch.
- FastAPI.
- Kotlin.
- Jetpack Compose.
- SQLite.
- ChromaDB.
- Gemini API.
- Modelos de embeddings.

2. Descripción general del proyecto

Sinapsia es una plataforma inteligente diseñada para analizar información documental, identificar elementos relevantes y establecer relaciones entre ellos, con el propósito de facilitar la comprensión de sistemas de conocimiento complejos.

La aplicación utilizará técnicas de procesamiento de lenguaje natural, aprendizaje automático y modelos de inteligencia artificial para transformar documentos no estructurados en información organizada y relacionada.

A diferencia de un sistema convencional de consulta documental, Sinapsia no se limitará a resumir textos o responder preguntas. Su objetivo será identificar reglas, conceptos, condiciones, procesos, entidades y dependencias, organizándolos en una estructura de conocimiento que permita explorar cómo se relacionan entre sí.

La información procesada podrá visualizarse mediante un grafo interactivo, en el que cada elemento representará un componente del conocimiento y cada conexión indicará una relación identificada entre ellos.

3. Planteamiento del problema

La información relacionada con procesos, procedimientos, reglas y sistemas de operación suele encontrarse distribuida en diferentes documentos y fuentes de información.

Esta distribución dificulta comprender cómo se relacionan los distintos elementos, identificar condiciones que afectan determinados procesos y reconocer las dependencias existentes entre reglas, responsables y procedimientos.

Los métodos tradicionales de consulta documental permiten localizar información o generar resúmenes, pero no necesariamente ofrecen una representación estructurada de las relaciones que existen entre los diferentes componentes de un sistema.

Como consecuencia, analizar información compleja puede requerir una cantidad considerable de tiempo y esfuerzo, especialmente cuando es necesario consultar múltiples documentos para comprender el funcionamiento de un proceso o determinar cómo una modificación puede afectar otros elementos.

Por lo tanto, surge la necesidad de desarrollar una herramienta que permita transformar información documental en estructuras de conocimiento relacionadas, facilitando su análisis, consulta y comprensión.

4. Justificación

El desarrollo de Sinapsia busca aprovechar las capacidades de la inteligencia artificial y el aprendizaje automático para mejorar la manera en que se analiza y comprende la información documental.

La plataforma permitirá identificar elementos relevantes dentro de diferentes fuentes de información y establecer relaciones entre ellos, facilitando la exploración de sistemas complejos.

Además, la incorporación de una red neuronal desarrollada y entrenada durante el proyecto permitirá aplicar conocimientos de aprendizaje automático en un escenario práctico, integrando el modelo dentro de una aplicación funcional.

El proyecto también permitirá experimentar con diferentes tecnologías y enfoques de inteligencia artificial, combinando modelos de clasificación, representaciones vectoriales, modelos de lenguaje y estructuras de conocimiento.

5. Objetivos

5.1 Objetivo general

Desarrollar una plataforma inteligente que utilice técnicas de procesamiento de lenguaje natural, aprendizaje automático e inteligencia artificial para analizar información documental, identificar sus elementos relevantes y establecer relaciones entre ellos, facilitando la comprensión y consulta de sistemas de conocimiento complejos.

5.2 Objetivos específicos

1. Desarrollar un mecanismo para importar y procesar documentos en formato PDF y texto.
2. Implementar técnicas de procesamiento de lenguaje natural para fragmentar y preparar la información.
3. Diseñar y entrenar una red neuronal capaz de clasificar fragmentos documentales según su contenido.
4. Implementar un mecanismo de representación vectorial para identificar información semánticamente relacionada.
5. Utilizar un modelo de lenguaje para extraer conceptos, reglas, condiciones, procesos y relaciones.
6. Diseñar una estructura de almacenamiento para organizar los elementos y sus relaciones.
7. Implementar una visualización gráfica e interactiva del conocimiento identificado.
8. Desarrollar un mecanismo de consulta que permita obtener explicaciones basadas en la información procesada y sus fuentes.

6. Concepto y funcionamiento

Sinapsia funcionará mediante un flujo de procesamiento que transformará documentos convencionales en una estructura de conocimiento explorable.

El funcionamiento general será el siguiente:

1. Importación: el usuario incorpora documentos PDF o texto.
2. Extracción: el sistema obtiene el contenido textual y conserva información de procedencia, como documento, página y sección.
3. Fragmentación: el contenido se divide en segmentos para facilitar su procesamiento.
4. Clasificación neuronal: una red neuronal propia analiza los fragmentos y predice el tipo de información que contienen.
5. Representación semántica: se generan embeddings para representar matemáticamente el significado de los fragmentos.
6. Análisis inteligente: un modelo de lenguaje identifica conceptos, reglas, condiciones, entidades, procesos y relaciones candidatas.
7. Organización: el sistema valida y almacena los elementos identificados junto con sus evidencias.
8. Visualización: se construye un grafo de conocimiento que permite explorar los elementos y sus conexiones.
9. Consulta: el usuario puede realizar preguntas y obtener respuestas fundamentadas en los documentos procesados.

7. Componentes de inteligencia artificial

La arquitectura de Sinapsia estará compuesta por diferentes módulos de inteligencia artificial. Cada uno tendrá una responsabilidad específica.

7.1 Red neuronal propia

Se desarrollará una red neuronal utilizando PyTorch, cuyo propósito será clasificar fragmentos de texto según el tipo de información que representan.

Las categorías iniciales serán:

- Reglas.
- Condiciones.
- Procesos.
- Entidades.
- Excepciones.
- Otros.

La red se entrenará mediante aprendizaje supervisado, utilizando un conjunto de datos etiquetado que contendrá ejemplos de cada categoría.

La arquitectura inicial propuesta será una red neuronal multicapa (MLP), que recibirá representaciones numéricas de los textos y producirá una clasificación.

Se evaluará mediante métricas como accuracy, precision, recall y F1-score.

La arquitectura podrá utilizar embeddings preentrenados como entrada, mientras que las capas de clasificación y sus parámetros serán diseñados y entrenados por el equipo del proyecto.

7.2 Modelo de embeddings

Se utilizará un modelo de embeddings multilingüe, inicialmente "intfloat/multilingual-e5-small", para convertir fragmentos de texto en vectores numéricos.

Estos vectores permitirán identificar fragmentos con significados similares, aunque utilicen palabras diferentes.

Sus principales funciones serán:

- Recuperación de información semánticamente relacionada.
- Identificación de fragmentos relevantes para una consulta.
- Apoyo en la búsqueda de relaciones candidatas.
- Recuperación de evidencia documental.

Este modelo se ejecutará localmente, reduciendo la dependencia de servicios externos para la generación de representaciones vectoriales.

7.3 Modelo de lenguaje (LLM)

Se utilizará Gemini como modelo de lenguaje inicial para interpretar información documental y realizar tareas que requieren comprensión contextual.

Sus responsabilidades incluirán:

- Identificar conceptos y elementos relevantes.
- Extraer reglas y condiciones.
- Reconocer procesos y entidades.
- Proponer relaciones entre elementos.
- Generar explicaciones.
- Responder preguntas utilizando información recuperada.

Las respuestas del modelo deberán producirse mediante estructuras controladas, preferentemente JSON, para facilitar su validación e integración con el backend.

La arquitectura contemplará una interfaz independiente del proveedor para permitir sustituir Gemini por otro modelo en futuras versiones.

7.4 Motor de conocimiento

Se desarrollará un módulo en Python encargado de organizar y validar los resultados generados por los componentes de inteligencia artificial.

Sus responsabilidades serán:

- Registrar los elementos identificados.
- Validar las referencias entre elementos.
- Crear relaciones explícitas.
- Asociar evidencias documentales.
- Construir la estructura del grafo.
- Administrar el estado de validación de las relaciones.

El motor evitará que la similitud semántica entre dos fragmentos se interprete automáticamente como una dependencia real.

8. Grafo de conocimiento

Uno de los componentes centrales de Sinapsia será la representación gráfica de la información procesada.

El grafo estará compuesto por nodos y relaciones.

8.1 Tipos de nodos

- Documento.
- Regla.
- Condición.
- Proceso.
- Entidad.
- Excepción.
- Concepto.

8.2 Tipos de relaciones

Se contemplan inicialmente las siguientes:

- DEPENDS_ON: un elemento depende de otro.
- CONSTRAINS: una regla restringe un proceso o elemento.
- TRIGGERS: una condición activa un proceso.
- EXCEPTION_TO: una excepción modifica la aplicación de una regla.
- AFFECTS: un elemento afecta a otro.
- BELONGS_TO: un elemento pertenece a otro.
- DEFINES: un elemento define otro.
- CONDITION_FOR: una condición es necesaria para un proceso.

Cada relación deberá conservar su explicación y la evidencia documental que justifica su existencia.

Las relaciones generadas por inteligencia artificial tendrán inicialmente un estado de propuesta, permitiendo su validación antes de considerarlas definitivas.

9. Arquitectura tecnológica

La solución estará dividida en dos componentes principales: una aplicación Android y un backend de procesamiento inteligente.

9.1 Aplicación móvil

Tecnologías: Kotlin y Jetpack Compose.

Será la interfaz mediante la cual los usuarios interactuarán con Sinapsia.

Funciones principales:

- Importar documentos.
- Consultar documentos procesados.
- Visualizar grafos de conocimiento.
- Explorar nodos y relaciones.
- Consultar evidencias.
- Realizar preguntas sobre la información.
- Consultar explicaciones de los elementos identificados.

9.2 Backend

Tecnología: Python con FastAPI.

Se encargará del procesamiento documental, ejecución de modelos de inteligencia artificial, almacenamiento y administración de las consultas.

Módulos principales:

- Gestión documental.
- Extracción de texto.
- Fragmentación.
- Clasificación neuronal.
- Generación de embeddings.
- Análisis mediante LLM.
- Recuperación de información.
- Administración del grafo.
- Generación de respuestas.

9.3 Almacenamiento

Se utilizarán dos mecanismos de almacenamiento:

SQLite:

- Documentos.
- Elementos de conocimiento.
- Relaciones.
- Evidencias.
- Estados de validación.

ChromaDB:

- Fragmentos documentales.
- Embeddings.
- Metadatos asociados a los fragmentos.

Esta separación permitirá administrar la información estructurada y la recuperación semántica sin mezclar sus responsabilidades.

10. Arquitectura general del sistema

El flujo de comunicación y procesamiento será:

Aplicación Android → FastAPI → Procesamiento documental → Red neuronal → Embeddings → Gemini → Motor de conocimiento → Almacenamiento → Visualización y consulta.

El backend será responsable de coordinar los diferentes componentes y exponer los resultados mediante una API REST.

La clave de Gemini permanecerá exclusivamente en el backend.

11. Funcionalidades del sistema

11.1 Gestión documental

- Importar archivos PDF.
- Introducir texto manualmente.
- Extraer y conservar el contenido.
- Consultar documentos procesados.

11.2 Análisis inteligente

- Clasificar fragmentos mediante la red neuronal.
- Identificar conceptos y reglas.
- Reconocer condiciones y excepciones.
- Extraer procesos y entidades.
- Proponer relaciones entre elementos.

11.3 Exploración del conocimiento

- Visualizar el grafo.
- Seleccionar nodos.
- Consultar relaciones.
- Consultar evidencias y documentos de origen.
- Explorar dependencias entre elementos.

11.4 Consultas inteligentes

El usuario podrá realizar preguntas como:

- ¿Cómo funciona este proceso?
- ¿Qué condiciones deben cumplirse?
- ¿Qué reglas afectan a este procedimiento?
- ¿Qué departamentos intervienen?
- ¿Qué excepciones existen?
- ¿Qué elementos dependen de esta regla?
- ¿Qué podría verse afectado si modificamos este procedimiento?

Las respuestas deberán utilizar la información recuperada de los documentos y mostrar sus referencias.

12. Estructura inicial del proyecto

La organización propuesta del repositorio será:

SINAPSIA/
│
├── CLAUDE.md
├── README.md
│
├── docs/
│   ├── PRODUCT_SPEC.md
│   ├── ARCHITECTURE.md
│   ├── DATA_MODEL.md
│   ├── API_CONTRACT.md
│   └── ROADMAP.md
│
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── core/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── services/
│   │   │   └── ai/
│   │   │       ├── neural_network/
│   │   │       ├── embeddings/
│   │   │       ├── llm/
│   │   │       ├── retrieval/
│   │   │       ├── knowledge/
│   │   │       └── rag/
│   │   └── main.py
│   │
│   ├── storage/
│   │   ├── sqlite/
│   │   └── chroma/
│   │
│   ├── datasets/
│   ├── trained_models/
│   ├── tests/
│   └── requirements.txt
│
└── android/
    └── Sinapsia/

Esta estructura representa una organización inicial. Su implementación deberá ajustarse al alcance real del MVP, evitando crear módulos innecesarios.

13. Alcance inicial (MVP)

Debido al tiempo limitado de desarrollo, se establecerá una primera versión funcional que permita demostrar el concepto principal de Sinapsia.

El MVP incluirá:

1. Importación de documentos PDF.
2. Extracción y fragmentación de texto.
3. Clasificación de fragmentos mediante una red neuronal entrenada por el equipo.
4. Generación y almacenamiento de embeddings.
5. Extracción de elementos y relaciones mediante Gemini.
6. Almacenamiento estructurado de nodos y relaciones.
7. Visualización básica del grafo.
8. Consulta de elementos y evidencias.
9. Preguntas sobre los documentos procesados.

Funciones fuera del alcance inicial

Se dejarán para futuras versiones:

- Detección avanzada de contradicciones.
- Actualización automática de grafos ante cambios documentales.
- Entrenamiento continuo del modelo.
- Colaboración multiusuario.
- Integración con sistemas empresariales externos.
- Modelos de lenguaje propios.
- Análisis de grandes repositorios documentales distribuidos.

14. Plan de desarrollo

Se propone organizar el desarrollo inicial en siete etapas:

Etapa| Actividades
1. Diseño| Definición de arquitectura, estructura y modelo de datos.
2. Procesamiento| Importación de PDF, extracción y fragmentación.
3. Aprendizaje automático| Preparación del dataset, diseño, entrenamiento y evaluación de la red neuronal.
4. Inteligencia artificial| Integración de embeddings y Gemini.
5. Conocimiento| Extracción, validación y almacenamiento de relaciones.
6. Interfaz| Visualización del grafo y consultas desde Android.
7. Integración| Pruebas, correcciones y demostración.

La prioridad será conseguir un flujo funcional de principio a fin, aunque algunas funcionalidades visuales o avanzadas deban simplificarse.

15. Resultados esperados

Al finalizar el desarrollo se espera contar con una aplicación funcional capaz de:

- Procesar documentos y extraer información relevante.
- Clasificar fragmentos utilizando una red neuronal propia.
- Identificar información semánticamente relacionada.
- Extraer conceptos, reglas, procesos y condiciones.
- Construir un grafo de conocimiento.
- Consultar relaciones y dependencias.
- Generar respuestas fundamentadas en evidencias documentales.

Desde el punto de vista académico, el proyecto permitirá demostrar la aplicación práctica de redes neuronales, aprendizaje supervisado, procesamiento de lenguaje natural, recuperación semántica e integración de modelos de inteligencia artificial.

16. Posibles aplicaciones

Sinapsia no estará limitada al ámbito académico. Su enfoque permitirá aplicarla en diferentes contextos donde exista información documental compleja.

Empresarial:

- Análisis de políticas internas.
- Comprensión de procedimientos.
- Identificación de dependencias entre procesos.
- Consulta de reglas operativas.

Técnico:

- Análisis de documentación de software.
- Comprensión de arquitecturas.
- Identificación de dependencias técnicas.
- Exploración de manuales y especificaciones.

Normativo:

- Análisis de reglamentos.
- Identificación de obligaciones y excepciones.
- Relación entre disposiciones.
- Consulta de condiciones de aplicación.

Académico:

- Análisis de material especializado.
- Relación entre conceptos.
- Exploración de teorías y procedimientos.
- Organización de conocimiento técnico.

17. Consideraciones y limitaciones

La información extraída mediante inteligencia artificial no deberá considerarse automáticamente correcta.

Las relaciones propuestas tendrán que conservar evidencia documental y podrán requerir validación humana.

El rendimiento de la red neuronal dependerá de la calidad, variedad y cantidad de datos utilizados durante su entrenamiento.

Asimismo, las respuestas generadas por el modelo de lenguaje estarán limitadas por la calidad de los documentos y la información recuperada.

La primera versión se enfocará en demostrar la viabilidad técnica del enfoque, sin pretender sustituir sistemas especializados de gestión documental o análisis normativo.

18. Visión del proyecto

Sinapsia busca evolucionar hacia una plataforma capaz de analizar información compleja como un sistema de conocimiento conectado, en lugar de tratar cada documento como una fuente aislada.

Su objetivo a largo plazo es permitir que las personas no solamente encuentren información, sino que comprendan cómo se relacionan los elementos que la componen, qué condiciones intervienen en su funcionamiento y qué dependencias pueden existir entre ellos.

La combinación de aprendizaje automático, procesamiento de lenguaje natural, modelos de lenguaje y grafos de conocimiento permitirá construir una herramienta orientada al análisis y comprensión de información en distintos dominios.