# Etiquetado a mano de oraciones de entrenamiento (a ciegas)

Son oraciones de **entrenamiento** (no de la prueba) en las que la red duda. No se muestra ninguna etiqueta previa. Escribe la clase después de `Etiqueta:` (RULE, CONDITION, PROCESS, EXCEPTION u OTHER) y las dudas en `Nota:`. Al terminar, `python scripts/build_dataset.py apply-train-review` guarda tus cambios en `data/labels/audit_day8.jsonl`.

## Guía de etiquetado

Llena `Etiqueta:` en **todas** las oraciones con una de estas cinco clases
(no hay etiquetas de modelo a la vista; así tu criterio es independiente). Anota dudas en `notes`.

| Clase | Qué es | Ejemplo |
|---|---|---|
| **RULE** | Obligación, prohibición o permiso independiente | "El proveedor deberá entregar el comprobante al cliente." |
| **CONDITION** | Requisito o circunstancia para acceder a algo o para que algo aplique | "Para abrir una cuenta se requiere identificación oficial vigente." |
| **PROCESS** | Paso, actividad o trámite (quién hace qué) | "El analista recibe la solicitud y la turna al área de crédito." |
| **EXCEPTION** | Caso en que una regla no aplica o se modifica (exclusión explícita) | "Esta política no aplica al personal contratado por honorarios." |
| **OTHER** | Títulos, objetivos, alcances, definiciones, vigencia, referencias, cifras sueltas | "El presente manual tiene por objeto establecer los lineamientos de atención." |

**Desempate:** `EXCEPTION > CONDITION > RULE > PROCESS > OTHER`. Ante la duda entre `OTHER` y otra clase, elige la otra.

**Reglas que más se confunden**
1. Manda la cláusula principal: "Cuando X, el hotel retendrá la primera noche" es RULE; "Para inscribirse, el solicitante debe contar con promedio de 8.5" es CONDITION (requisito de acceso).
2. EXCEPTION exige una exclusión explícita ("salvo", "excepto", "a menos que", "no aplica"). "Siempre y cuando" es CONDITION.
3. En textos normativos, el futuro expresa deber ("La Procuraduría admitirá las pruebas" = RULE). Un paso en presente o infinitivo ("Recibe la solicitud", "Registrar el trámite") es PROCESS.
4. Competencias o responsabilidades ("Corresponde a la Dirección autorizar…") son PROCESS, o RULE si llevan "deberá".
5. Montos: una norma con mecanismo o responsable ("La Comisión fijará cada enero la cuota…") es RULE; un enunciado que solo informa un valor ("…se actualiza para quedar en $1,850.00") es OTHER.
6. Vigencia, entrada en vigor, derogaciones y publicación: OTHER. Principios abstractos y definiciones: OTHER (pero una lista bajo "Son obligaciones del proveedor:" es RULE en cada inciso).
7. Permisos ("podrá") y compromisos ("se comprometen a…") son RULE. Fragmentos cortados o que solo dicen una cifra: OTHER.
8. "Siempre que / siempre y cuando X, [efecto]": si la condición va al inicio y lo principal es una consecuencia, es RULE ("Siempre que el producto presente defectos de fábrica, el proveedor sustituirá el artículo."; "Siempre y cuando el pago se realice en los primeros cinco días, se aplicará una bonificación."). Es CONDITION si la condición cierra la oración como requisito de acceso ("El reembolso procede siempre que el producto se devuelva sin uso.").

9. Los nodos de decisión de un flujo (afirmaciones o preguntas que bifurcan un procedimiento, como "¿Cumple con los requisitos?" o "La documentación es correcta") son CONDITION. Las referencias de flujo sin contenido ("Inicio", "Fin", "Conector A") son OTHER.

Las filas `test_out` son de un dominio distinto al del entrenamiento; las `test_in` son todas las oraciones del capítulo 12.


---

**1.** `nom030_stps_2009-0163` · standards · p. 10

> La presente Norma Oficial Mexicana entrará en vigor a los noventa días naturales siguientes a su publicación en el Diario Oficial de la Federación.

Etiqueta: OTHER
Nota: 

**2.** `nom004_ssa3_2012-0223` · standards · p. 11

> Identificación del personal que realizó el estudio;

Etiqueta: OTHER
Nota: 

**3.** `tecnm_cap19_especialidades-0048` · academic · p. 7

> El oficio de autorización de la especialidad debe dirigirse al Departamento Académico con copia a la Subdirección Académica, a la División de Estudios Profesionales y al Departamento de Servicios Escolares o sus equivalentes en los Institutos Tecnológicos Descentralizados (Anexo XL).

Etiqueta: RULE
Nota: 

**4.** `ley_lfpc-0149` · legal · p. 12

> El Procurador Federal del Consumidor tendrá las siguientes atribuciones: Informar al Secretario de Economía sobre los asuntos que sean de la competencia de la Procuraduría;

Etiqueta: PROCESS
Nota: 

**5.** `profeco_contrato_empeno-0152` · commerce · p. 9

> JURISDICCIÓN.- Para todo lo relativo a la interpretación, aplicación y cumplimiento del contrato, “LAS PARTES” acuerdan someterse en la vía administrativa a la Procuraduría Federal del Consumidor, y en caso de subsistir diferencias, a la jurisdicción de los tribunales competentes del lugar donde se celebra este contrato.

Etiqueta: RULE
Nota: 

**6.** `tecnm_cap16_distancia-0039` · academic · p. 6

> Diseña rúbricas, listas de cotejo o cualquier otro instrumento de evaluación para las actividades de aprendizaje, las cuales deben ser ingresadas en la plataforma de creación-producción de materiales educativos digitales del TecNM, para su validación y posterior implementación en la plataforma de aprendizaje designada por el Instituto.

Etiqueta: PROCESS
Nota: 

**7.** `nom251_ssa1_2009-0165` · standards · p. 10

> El agua que esté en contacto directo con alimentos, bebidas o suplementos alimenticios, materias primas, superficies en contacto con el mismo, envase primario o aquella para elaborar hielo debe ser potable y cumplir con los límites permisibles de cloro residual libre y de organismos coliformes totales y fecales establecidos en la Modificación a la NOM-127-SSA1-1994, citada en al apartado de referencias, debiendo llevarse un registro diario del contenido de cloro residual libre.

Etiqueta: RULE
Nota: 

**8.** `ley_lfpc-0794` · legal · p. 64

> Cuarto.- En tanto se expide el Reglamento correspondiente, seguirán aplicándose los capítulos I a IV y VII del Título II del Reglamento del Registro Público de Comercio, publicado en el Diario Oficial de la Federación el 22 de enero de 1979, en lo que no se opongan a lo dispuesto en el presente Decreto.

Etiqueta: EXCEPTION
Nota: Disposición transitoria: mantiene la aplicación de normas anteriores solo mientras no se opongan al Decreto.

**9.** `inegi_mp_2011-1248` · administrative · p. 113

> (Continúa a actividad 90) No ¿Cambio de ubicación el aparato?

Etiqueta: CONDITION
Nota: 

**10.** `profeco_contrato_empeno-0132` · commerce · p. 8

> APLICACIÓN DEL PRODUCTO DE LA VENTA Y REMANENTE.- “EL CONSUMIDOR” autoriza a “EL PROVEEDOR” a aplicar el producto de la venta de la Prenda, al pago de la obligación principal, a los intereses, almacenaje, y comisión por comercialización.

Etiqueta: RULE
Nota: 

**11.** `se_ingreso_personal-1410` · administrative · p. 147

> Emite resolución de archivo de causa

Etiqueta: PROCESS
Nota: 

**12.** `profeco_etica_ecommerce-0074` · commerce · p. 4

> Autorregulación y medios propios para solucionar conflictos Las tiendas virtuales o plataformas de comercio electrónico deberán contar con mecanismos propios para solucionar los conflictos con los consumidores cuando exista algún incumplimiento a las obligaciones que se establecen en la Ley Federal de Protección al Consumidor, en la Norma Mexicana de Comercio Electrónico (NMX-COE-001-SCFI-2018) y en este Código.

Etiqueta: RULE
Nota: 

**13.** `nom004_ssa3_2012-0237` · standards · p. 12

> Nombre completo y firma del médico que proporciona la información y recaba el consentimiento para el acto específico que fue otorgado, en su caso, se asentarán los datos del médico tratante.

Etiqueta: OTHER
Nota: Fragmento de una lista de datos que deben constar en el expediente; no contiene una cláusula normativa completa.

**14.** `unam_reglamento_inscripciones-0100` · academic · p. 10

> La interpretación de este ordenamiento quedará a cargo del Abogado General.

Etiqueta: PROCESS
Nota: 

**15.** `ley_lfpc-0541` · legal · p. 43

> Presentada la reclamación se tendrá por interrumpido el término para la prescripción de las acciones legales correspondientes, durante el tiempo que dure el procedimiento.

Etiqueta: RULE
Nota: 

**16.** `ley_lfpc-1223` · legal · p. 115

> CUARTO.- El monto de la multa a que se refiere el artículo 126 de la Ley Federal de Protección al Consumidor, se actualiza para quedar en un mínimo de $366.52 y un máximo de $1’172,864.36.

Etiqueta: OTHER
Nota: 

**17.** `tecnm_cap19_especialidades-0051` · academic · p. 8

> Una especialidad será cancelada automáticamente cuando termine su periodo de vigencia.

Etiqueta: RULE
Nota: 

**18.** `inegi_mp_2011-0089` · administrative · p. 11

> La Dirección de Tecnologías de la Información y Comunicaciones proporcionará la prestación de Servicios y el Servicio de Soporte de Calidad y Eficiencia acorde a las necesidades del usuario;

Etiqueta: PROCESS
Nota: 

**19.** `profeco_distintivo_digital-0008` · commerce · p. 1

> Que dentro de los principios básicos de las relaciones de consumo, se encuentra la información adecuada y clara sobre los diferentes productos y servicios, con especificación correcta de cantidad, características, composición, calidad y precio, así como sobre los riesgos que representen, por lo cual, es importante que los consumidores adviertan en las páginas electrónicas un distintivo otorgado por esta Procuraduría, que les genere confianza para realizar las transacciones electrónicas en las páginas que cuenten con dicho distintivo institucional, ya que con tal herramienta también se corrobora la existencia física y legal de un negocio, e indica que la empresa que lo porta cumple con la legislación vigente;

Etiqueta: OTHER
Nota: Considerando o exposición de motivos sobre la utilidad del distintivo; no establece por sí mismo una obligación.

**20.** `profeco_contrato_empeno-0086` · commerce · p. 5

> Obligaciones: No enajenar, gravar, o comprometer los bienes entregados en garantía prendaría, mientras esté vigente el presente Contrato.

Etiqueta: RULE
Nota: 

**21.** `nom035_stps_2018-0059` · standards · p. 3

> Practicar exámenes médicos y evaluaciones psicológicas a los trabajadores expuestos a violencia laboral y/o a los factores de riesgo psicosocial, cuando existan signos o síntomas que denoten alguna alteración a su salud y el resultado de la identificación y análisis de los factores de riesgo psicosocial, a que se refiere el numeral 7.1 y 7.2 de esta Norma, así lo sugiera y/o existan quejas de violencia laboral mediante los mecanismos a que alude el numeral 8.1, inciso b) de la presente Norma.

Etiqueta: RULE
Nota: 

**22.** `tecnm_cap05_evaluacion-0001` · academic · p. 1

> Se aplica a todos los estudiantes inscritos en las asignaturas de cualquier plan de estudios de nivel licenciatura para la formación y desarrollo de competencias profesionales en los Institutos, Unidades y Centros adscritos al TecNM.

Etiqueta: CONDITION
Nota: 

**23.** `ley_lfpc-0036` · legal · p. 4

> Para este propósito, elaborará contenidos y materiales educativos en esta materia a fin de ponerlos a disposición del público por los medios a su alcance, incluyendo su distribución en los establecimientos de los proveedores, previo acuerdo con éstos.

Etiqueta: PROCESS
Nota: 

**24.** `nom030_stps_2009-0189` · standards · p. 11

> II.2 Seguimiento a la salud de los trabajadores II.2.1 Exámenes médicos II.2.1.1 Ingreso: El responsable de la selección del personal solicitará al servicio médico el examen, estableciendo fecha y hora del mismo.

Etiqueta: PROCESS
Nota: 

**25.** `se_ingreso_personal-1344` · administrative · p. 139

> Nota: La CASCE será la responsable de supervisar que las RECOMEXT den cumplimiento al calendario autorizado de pago de sueldos, ayudas y otras prestaciones y que todos los pagos se realicen a servicios efectivamente devengados.

Etiqueta: PROCESS
Nota: 

**26.** `ley_lfpc-0791` · legal · p. 64

> Las presentes reformas no implican modificación alguna a las disposiciones legales aplicables en materia civil para el Distrito Federal, por lo que siguen vigentes para el ámbito local de dicha entidad todas y cada una de las disposiciones del Código Civil para el Distrito Federal en Materia Común y para toda la República en Materia Federal, vigentes a la entrada en vigor del presente Decreto.

Etiqueta: OTHER
Nota: 

**27.** `ley_lfpc-1020` · legal · p. 94

> CUARTO.- El monto de la multa prevista en el artículo 126 de la Ley Federal de Protección al Consumidor, se actualiza para quedar en un mínimo de $214.40 y en un máximo de $686,097.95.

Etiqueta: OTHER
Nota: 

**28.** `se_ingreso_personal-0654` · administrative · p. 64

> ¿La DGPPC autoriza la AP/interna?

Etiqueta: CONDITION
Nota: 

**29.** `ley_lfpc-0086` · legal · p. 7

> La Procuraduría se organizará de manera desconcentrada para el despacho de los asuntos a su cargo, con oficinas centrales, delegaciones, subdelegaciones y demás unidades administrativas que estime convenientes, en los términos que señalen los reglamentos y su estatuto.

Etiqueta: RULE
Nota: 

**30.** `unam_reglamento_examenes-0125` · academic · p. 12

> En las opciones en que se requiera la participación de un tutor o asesor para la obtención del título de licenciatura, éste será seleccionado por el alumno de un listado elaborado mediante los mecanismos determinados por el consejo técnico o el comité académico correspondiente.

Etiqueta: PROCESS
Nota: Describe el mecanismo de selección del tutor o asesor, no una obligación autónoma expresada directamente al alumno.

**31.** `unam_reglamento_examenes-0167` · academic · p. 16

> SEGUNDO.- Las calificaciones obtenidas antes de la entrada en vigor de estas reformas se expresarán y tendrán las equivalencias siguientes:

Etiqueta: OTHER
Nota: 

**32.** `se_ingreso_personal-1592` · administrative · p. 171

> Realizar el proceso de certificación de las personas Servidoras Públicas de Carrera Titulares próximas a cumplir 5 años en su puesto conforme a las disposiciones señaladas en la Ley del Servicio Profesional de Carrera en la Administración Pública Federal, su Reglamento y demás disposiciones aplicables, a fin de obtener su permanencia en el mismo.

Etiqueta: PROCESS
Nota: 

**33.** `se_tramites_pago-0965` · administrative · p. 98

> La información cumple con lo requerido por la ASF.

Etiqueta: CONDITION
Nota: 

**34.** `unam_reglamento_inscripciones-0016` · academic · p. 3

> Artículo 7o.- La Comisión de Trabajo Académico del Consejo Universitario actuará como órgano consultivo en los procesos de ingreso y selección a cargo de la administración central, emitiendo las recomendaciones pertinentes con el fin de contribuir a su mejoramiento.

Etiqueta: PROCESS
Nota: 

**35.** `se_tramites_pago-1891` · administrative · p. 201

> Envía correo electrónico a las UR’s dentro de los 3 días hábiles posteriores al término de cada trimestre para solicitar el envío de los informes de los Actos Jurídicos.

Etiqueta: PROCESS
Nota: 

**36.** `tecnm_cap05_evaluacion-0064` · academic · p. 8

> Las valoraciones numéricas asignadas por el profesor, a una competencia, indican el nivel de desempeño con que el estudiante alcanzó la competencia y estará sustentada en los métodos, técnicas e instrumentos de evaluación que utilice el (la) profesor(a) para la asignatura, tomando como referencia los indicadores de alcance que se describen en la Tabla 1 que a continuación se presenta.

Etiqueta: OTHER
Nota: 

**37.** `profeco_distintivo_digital-0046` · commerce · p. 3

> Además de contar con la solicitud de registro mencionada en el artículo anterior, el proveedor deberá cumplir con los siguientes requisitos: Contar con certificado vigente de seguridad "https" para el sitio web de la tienda virtual.

Etiqueta: CONDITION
Nota: Requisito específico para obtener el registro del Distintivo Digital.

**38.** `ley_lfpc-0769` · legal · p. 61

> ARTICULO DECIMO QUINTO.- Las instituciones de crédito, seguirán sujetas al régimen de supervisión previsto en la Ley para la Coordinación de los Sistemas de Ahorro para el Retiro, en tanto administren la cuenta individual del seguro de retiro a que se refiere la Ley del Seguro Social que dejará de estar en vigor el día 31 de diciembre de 1996.

Etiqueta: OTHER
Nota: 

**39.** `ley_lfpc-0912` · legal · p. 79

> Se reforman los artículos 73 TER, fracción XII; 92, el primer y último párrafos; 92 TER; 98 BIS; 128 y 131; se adicionan los artículos 73 QUÁTER y 73 QUINTUS a la Ley Federal de Protección al Consumidor, para quedar como sigue:

Etiqueta: OTHER
Nota: 

**40.** `profeco_contrato_empeno-0078` · commerce · p. 5

> Expuesto lo anterior, “LAS PARTES” se sujetan al contenido de las siguientes:

Etiqueta: OTHER
Nota: 

**41.** `nom004_ssa3_2012-0381` · standards · p. 16

> Se identifica si es reingreso por la misma afección en el año

Etiqueta: PROCESS
Nota: 

**42.** `tecnm_cap16_distancia-0077` · academic · p. 12

> Durante el curso el estudiante deberá atender la mecánica de entrega (indicada por el docente asesor de educación a distancia) de las evidencias de aprendizaje y la forma de trabajar del proyecto integrador.

Etiqueta: RULE
Nota: 

**43.** `tecnm_cap19_especialidades-0043` · academic · p. 6

> Las Instituciones adscritas al TecNM deben solicitar el registro e incorporación al catálogo de especialidades a la Dirección de Docencia e Innovación Educativa del TecNM, de manera electrónica a través de la plataforma tecnológica que señale de acuerdo con lo siguiente:

Etiqueta: RULE
Nota: 

**44.** `nom251_ssa1_2009-0002` · standards · p. 1

> MIGUEL ANGEL TOSCANO VELASCO, Comisionado Federal para la Protección contra Riesgos Sanitarios y Presidente del Comité Consultivo Nacional de Normalización de Regulación y Fomento Sanitario, con fundamento en los artículos 39 fracción XXI de la Ley Orgánica de la Administración Pública Federal; 4o. de la Ley Federal de Procedimiento Administrativo; 3 fracción XXIV, 13 apartado A fracciones I y II, 17 Bis fracciones II y III; 17 Bis 2; 194 fracción I, 195, 197, 199, 201, 205, 210, 214 y 215 de la Ley General de Salud; 38 fracción II, 40 fracciones I y II, V, XI, XII y XIII, 41, 43 y 47 fracción IV de la Ley Federal sobre Metrología y Normalización; 1, 4, 8, 13, 15, 28, 30, 210 y quinto transitorio del Reglamento de Control Sanitario de Productos y Servicios; 28 del Reglamento de la Ley Federal sobre Metrología y Normalización; 2 literal C fracción X del Reglamento Interior de la Secretaría de Salud y 3 fracción I inciso c y d, fracción II, 10 fracciones IV y VIII del Reglamento de la Comisión Federal para la Protección contra Riesgos Sanitarios, me permito ordenar la publicación en el Diario Oficial de la Federación de la Norma Oficial Mexicana NOM-251-SSA1-2009, Prácticas de higiene para el proceso de alimentos, bebidas o suplementos alimenticios.

Etiqueta: OTHER
Nota: 

**45.** `nom030_stps_2009-0174` · standards · p. 10

> Se recomienda al patrón consultar las disposiciones aplicables de la Secretaría de Salud.

Etiqueta: RULE
Nota: 

**46.** `ley_lfpc-1161` · legal · p. 110

> CUARTO.- El monto de la multa a que se refiere el artículo 126 de la Ley Federal de Protección al Consumidor, se actualiza para quedar en un mínimo de $280.98 y un máximo de $899,152.91.

Etiqueta: OTHER
Nota: 

**47.** `tecnm_cap19_especialidades-0010` · academic · p. 2

> La especialidad debe ser elegida por el estudiante a partir de haber acreditado el 60% de su plan de estudios.

Etiqueta: CONDITION
Nota: 

**48.** `ley_lfpc-0379` · legal · p. 30

> El contrato que se pretenda registrar en los términos del párrafo segundo del artículo 73, deberá cumplir al menos, con los siguientes requisitos: En su caso, las garantías para el cumplimiento del contrato, así como los gastos reembolsables y forma para su aplicación;

Etiqueta: CONDITION
Nota: Elemento de la lista de requisitos que debe cumplir el contrato para su registro.

**49.** `tecnm_cap16_distancia-0024` · academic · p. 4

> En modalidad mixta la distribución de horas en plataforma educativa y las presenciales en aula o laboratorio, se dosifica con base en los créditos asignados para cada asignatura, tomando en cuenta las horas teóricas y las horas prácticas.

Etiqueta: OTHER
Nota: 

**50.** `tecnm_cap16_distancia-0022` · academic · p. 4

> En algunas circunstancias por su propia naturaleza el Servicio Social (ver CAPÍTULO 11) y la Residencia Profesional (ver CAPÍTULO 12) pueden requerir realizarse con carga mínima o sin carga de asignaturas.

Etiqueta: OTHER
Nota: 

**51.** `ley_lfpc-1123` · legal · p. 105

> Segundo.- A partir de la fecha en que entre en vigor este Decreto, se dejan sin efecto las disposiciones que contravengan o se opongan al mismo.

Etiqueta: OTHER
Nota: 

**52.** `inegi_mp_2011-1040` · administrative · p. 94

> Libera solicitud.

Etiqueta: PROCESS
Nota: 

**53.** `inegi_mp_2011-0779` · administrative · p. 74

> ¿Existe penalización por entrega fuera del tiempo establecido en el contrato?

Etiqueta: CONDITION
Nota: 

**54.** `nom004_ssa3_2012-0117` · standards · p. 8

> Resultados relevantes de los estudios de los servicios auxiliares de diagnóstico y tratamiento que hayan sido solicitados previamente;

Etiqueta: OTHER
Nota: Fragmento de una lista de datos clínicos; no contiene una oración normativa completa.

**55.** `inegi_mp_2011-0091` · administrative · p. 11

> La Dirección de Tecnologías de la Información y Comunicaciones será responsable del monitoreo de servicios de comunicación: telefonía, red local, red nacional y red inalámbrica;

Etiqueta: PROCESS
Nota: 

**56.** `se_tramites_pago-0278` · administrative · p. 34

> De los (las) analistas involucrados (as) apegarse a las actividades de este procedimiento.

Etiqueta: RULE
Nota: 

**57.** `tecnm_cap16_distancia-0053` · academic · p. 8

> Los contenidos son revisados previamente a la asesoría o clase por los estudiantes, y la práctica, elaboración de tareas, resolución de problemas y/o dudas son realizadas en asesoría o clase.

Etiqueta: PROCESS
Nota: 

**58.** `ley_lfpc-1211` · legal · p. 114

> CUARTO.- El monto de la multa a que se refiere el artículo 126 de la Ley Federal de Protección al Consumidor, se actualiza para quedar en un mínimo de $350.57 y un máximo de $1’121,835.75.

Etiqueta: OTHER
Nota: 

**59.** `profeco_distintivo_digital-0038` · commerce · p. 2

> Además de contar con la solicitud de registro mencionada en el artículo anterior, el proveedor deberá cumplir con los siguientes requisitos: Acreditar su personalidad jurídica;

Etiqueta: CONDITION
Nota: 

**60.** `ley_lfpc-0923` · legal · p. 81

> CUARTO.- El monto de la multa prevista en el artículo 126 de la Ley Federal de Protección al Consumidor, se actualiza para quedar en un mínimo de $190.64 y en un máximo de $610,070.56.

Etiqueta: OTHER
Nota: 

**61.** `nom035_stps_2018-0116` · standards · p. 6

> deberán estar validados conforme a lo siguiente: Tener validez de constructo mediante análisis factorial confirmatorio cumpliendo con medidas e índices de ajuste siguientes: De parsimonia con el índice Ji cuadrada normada: X2/gl menor o igual a 5, y

Etiqueta: CONDITION
Nota: Requisito técnico de validación de los instrumentos.

**62.** `tecnm_cap19_especialidades-0052` · academic · p. 8

> El Departamento Académico puede solicitar la cancelación de una especialidad al (a la) Director(a) del Instituto, antes de que culmine su periodo de vigencia con base en los resultados de la evaluación.

Etiqueta: RULE
Nota: 

**63.** `nom035_stps_2018-0319` · standards · p. 16

> o La realización de reuniones periódicas (semestrales o anuales) de seguimiento a las actividades establecidas para el apoyo social y, en su caso, extraordinarias si ocurren eventos que pongan en riesgo la salud del trabajador o al centro de trabajo;

Etiqueta: PROCESS
Nota: Elemento de una lista de actividades de seguimiento; se refiere a la realización de reuniones.

**64.** `profeco_distintivo_digital-0044` · commerce · p. 3

> Además de contar con la solicitud de registro mencionada en el artículo anterior, el proveedor deberá cumplir con los siguientes requisitos: Copia de la constancia vigente de su inscripción en el Registro Nacional de Turismo, en su caso;

Etiqueta: CONDITION
Nota: 

**65.** `unam_reglamento_inscripciones-0084` · academic · p. 9

> La reinscripción se llevará al cabo a petición del interesado, en las fechas y términos que señalen los instructivos correspondientes.

Etiqueta: CONDITION
Nota: 

**66.** `ley_lfpc-0393` · legal · p. 31

> Se entenderá por defectos o fallas leves, todos aquellos que no sean graves.

Etiqueta: OTHER
Nota: 

**67.** `tecnm_cap08_movilidad-0012` · academic · p. 2

> Realizar cursos de verano, especialidad, residencia profesional, veranos de investigación, entre otros, dentro o fuera de las Instituciones adscritas al TecNM, de conformidad con lo que se señala en el lineamiento correspondiente.

Etiqueta: PROCESS
Nota: 

**68.** `nom004_ssa3_2012-0328` · standards · p. 14

> Fecha y hora de elaboración

Etiqueta: OTHER
Nota: 

**69.** `se_tramites_pago-0443` · administrative · p. 51

> Para la apertura o modificación de una cuenta bancaria

Etiqueta: OTHER
Nota: Fragmento que funciona como encabezado o contexto de un procedimiento.

**70.** `nom251_ssa1_2009-0325` · standards · p. 16

> Establecimiento de servicio de alimentos o bebidas Los establecimientos de servicios de alimentos o bebidas además de cumplir con lo establecido en el capítulo 5, deben cumplir con este capítulo:

Etiqueta: RULE
Nota: 

**71.** `se_tramites_pago-1968` · administrative · p. 209

> La información es consistente y cumple con los requisitos normativos

Etiqueta: CONDITION
Nota: 

**72.** `tecnm_cap20_investigacion-0025` · academic · p. 5

> El registro de una línea de investigación se otorga a la institución que lo solicita -previo análisis y dictamen por un equipo de evaluadores expertos – y tiene vigencia únicamente mientras haya por lo menos un proyecto asociado vigente, por lo que su permanencia está condicionada a la productividad que se presente en el informe anual, a la Dirección de Docencia e Innovación Educativa del TecNM.

Etiqueta: CONDITION
Nota: La vigencia del registro depende de que exista al menos un proyecto asociado vigente.

**73.** `profeco_etica_ecommerce-0025` · commerce · p. 2

> Para efectos del presente Código de Ética en materia de Comercio Electrónico, se entenderá por: Datos Personales: Cualquier información concerniente a una persona física identificada o identificable. Se considera que una persona es identificable cuando su identidad pueda determinarse directa o indirectamente a través de cualquier información;

Etiqueta: OTHER
Nota: 

**74.** `profeco_etica_ecommerce-0081` · commerce · p. 5

> Una vez recibida la solicitud y documentación, se procederá a su revisión para determinar si se cumple con los requisitos señalados en el presente acuerdo, y si del análisis que realice la Procuraduría, advierte la falta de algún requisito para obtener el Código de Ética, notificará mediante correo electrónico de esta circunstancia al proveedor, a efecto de que éste lo subsane en un plazo máximo de 15 días hábiles por la misma vía, asimismo, una vez que haya transcurrido el plazo previamente señalado sin que se subsane el requisito o requisitos faltantes por parte del proveedor, se entenderá por negada la solicitud, pudiendo el proveedor iniciar una nueva solicitud.

Etiqueta: PROCESS
Nota: 

**75.** `tecnm_cap08_movilidad-0031` · academic · p. 4

> Emite el oficio de solicitud de no inconveniencia (Anexo XI) a la institución receptora tomando como base el dictamen de compatibilidad que elaboró la División de Estudios Profesionales o el equivalente en los Institutos Tecnológicos Descentralizados.

Etiqueta: PROCESS
Nota: 

**76.** `ley_lfpc-1023` · legal · p. 94

> SEPTIMO.- El monto de la multa prevista en el artículo 128 bis de la Ley Federal de Protección al Consumidor, se actualiza para quedar en un mínimo de $128,643.37 y en un máximo de $3,602,014.24.

Etiqueta: OTHER
Nota: 

**77.** `nom030_stps_2009-0126` · standards · p. 7

> Documental o entrevista Es válido que se presente como evidencia documental del cumplimiento, folletos, videos, carteles o cualquier otra documentación.

Etiqueta: RULE
Nota: 

**78.** `ley_lfpc-0292` · legal · p. 23

> Para efectos de lo dispuesto en la presente ley, serán casas de empeño los proveedores personas físicas o morales no reguladas por leyes y autoridades financieras que en forma habitual o profesional realicen u oferten al público contrataciones u operaciones de mutuo con interés y garantía prendaria.

Etiqueta: OTHER
Nota: 

**79.** `tecnm_cap16_distancia-0034` · academic · p. 6

> En su papel de facilitador del proceso enseñanza-aprendizaje, es responsable de la impartición de la asignatura y deberá cumplir con el programa de estudio establecido para ella, dicha asignatura deberá estar considerada en su horario o programa de trabajo designado por el Instituto.

Etiqueta: RULE
Nota: 

**80.** `tecnm_cap05_evaluacion-0006` · academic · p. 2

> El alcance de una competencia, corresponde al logro, por parte del estudiante, de una serie de indicadores que determina su nivel de desempeño como excelente, notable, bueno, suficiente o insuficiente, y dicho nivel de desempeño se traduce en la asignación de una valoración numérica, que es la que finalmente expresa el alcance.

Etiqueta: OTHER
Nota: 

**81.** `ley_lfpc-0080` · legal · p. 7

> La Secretaría, en los casos en que se requiera, emitirá criterios y lineamientos para la interpretación de las normas a que se refiere este precepto.

Etiqueta: RULE
Nota: 

**82.** `unam_reglamento_inscripciones-0106` · academic · p. 11

> General de Inscripciones TERCERO.- Las disposiciones sobre permanencia se aplicarán a quienes ingresen al ciclo de bachillerato o al ciclo de licenciatura, a partir de la fecha de entrada en vigor de estas modificaciones.

Etiqueta: CONDITION
Nota: 

**83.** `unam_reglamento_inscripciones-0020` · academic · p. 3

> Colegio de Ciencias y Humanidades que hayan concluido sus estudios en un máximo de cuatro años, contados a partir de su ingreso, con un promedio mínimo de siete.

Etiqueta: CONDITION
Nota: Fragmento que expresa condiciones de elegibilidad para el ingreso o permanencia.

**84.** `nom004_ssa3_2012-0242` · standards · p. 12

> Procedimientos que requieren anestesia general o regional;

Etiqueta: CONDITION
Nota: Fragmento que identifica el tipo de procedimiento al que se refiere el requisito.

**85.** `nom035_stps_2018-0557` · standards · p. 26

> II.2 Para la aplicación del cuestionario deberán cumplirse, al menos, las condiciones siguientes: Antes de iniciar la aplicación del cuestionario deberá: Explicar el objetivo de la evaluación;

Etiqueta: PROCESS
Nota: 

**86.** `nom030_stps_2009-0196` · standards · p. 11

> El reporte de aptitud física para el puesto será proporcionado al departamento de personal por el servicio médico.

Etiqueta: RULE
Nota: 

**87.** `tecnm_cap20_investigacion-0039` · academic · p. 6

> El expediente para el registro de un Proyecto de Investigación Educativa debe estar integrado por:

Etiqueta: OTHER
Nota: 

**88.** `ley_lfpc-0712` · legal · p. 54

> En cumplimiento de lo dispuesto por la fracción I del Artículo 89 de la Constitución Política de los Estados Unidos Mexicanos y para su debida publicación y observancia, expido el presente Decreto en la residencia del Poder Ejecutivo Federal, en la Ciudad de México, Distrito Federal, a los veintidós días del mes de diciembre de mil novecientos noventa y dos.- Carlos Salinas de Gortari.- Rúbrica.- El Secretario de Gobernación, Fernando Gutiérrez Barrios.- Rúbrica.

Etiqueta: OTHER
Nota: 

**89.** `nom035_stps_2018-0555` · standards · p. 26

> II.2 Para la aplicación del cuestionario deberán cumplirse, al menos, las condiciones siguientes: Antes de iniciar la aplicación del cuestionario deberá: Verificar que las condiciones de las instalaciones y mobiliario sean idóneas;

Etiqueta: PROCESS
Nota: 

**90.** `nom030_stps_2009-0190` · standards · p. 11

> Para cumplir con este objetivo se establecerán los perfiles biológicos de aptitud de los candidatos para el puesto de trabajo específico.

Etiqueta: RULE
Nota: 

**91.** `nom251_ssa1_2009-0561` · standards · p. 24

> En muchos casos, aunque ha sido útil para explicar la lógica y el nivel de comprensión que se necesitan para determinar los PCC, no es específico para todas las operaciones de la cadena alimentaria, por ejemplo el sacrificio, y, en consecuencia, deberá utilizarse teniendo en cuenta la opinión de los profesionales y, en algunos casos, debería modificarse.

Etiqueta: RULE
Nota: 

**92.** `nom251_ssa1_2009-0199` · standards · p. 11

> Se debe contar con recipientes identificados y con tapa para los residuos.

Etiqueta: RULE
Nota: 

**93.** `tecnm_cap08_movilidad-0032` · academic · p. 5

> Recibe el documento oficial de la institución receptora, que certifique la acreditación o no acreditación de las asignaturas o actividades académicas realizadas por el estudiante en movilidad, (si son de una IES extranjera, deben estar traducidos al español), y lo conserva en el expediente del estudiante una vez que se hayan asentado en su historial académico.

Etiqueta: PROCESS
Nota: 

**94.** `profeco_distintivo_digital-0076` · commerce · p. 4

> La vigilancia y verificación del cumplimiento de los presentes Lineamientos por parte de los proveedores, estará a cargo de las Subprocuradurías de Servicios y la de Telecomunicaciones, en el ámbito de sus respectivas competencias, quienes serán las encargadas de vigilar el cumplimiento de los presentes lineamientos.

Etiqueta: PROCESS
Nota: 

**95.** `se_ingreso_personal-0294` · administrative · p. 31

> Las Unidades Responsables realizan mediante los sistemas correspondientes, la solicitud de reintegro a la DGPPC, acompañando para tal efecto la documentación soporte, en el caso de recursos no erogados Requisitos: El reintegro de recursos siempre presupone la generación de la línea de captura para el abono a las cuentas de la Tesorería autorizadas para este propósito, o bien, en los términos que determine la propia Tesorería.

Etiqueta: CONDITION
Nota: La oración combina el trámite de reintegro con un requisito previo; se etiqueta por la condición necesaria para efectuarlo.

**96.** `inegi_mp_2011-1183` · administrative · p. 108

> SI ¿Enciende CPU y no encuentra el disco duro?

Etiqueta: CONDITION
Nota: 

**97.** `profeco_distintivo_digital-0061` · commerce · p. 3

> Una vez recibida la documentación, las Subprocuradurías de Servicios y de Telecomunicaciones, a través de la Dirección General de Procedimientos y la Dirección General de Protección al Consumidor de Telecomunicaciones, respectivamente según su competencia, procederán a su revisión para determinar si se cumple con los requisitos señalados en los artículos 3, 7 y 8 de los presentes Lineamientos, y si del análisis que realicen, se advierte la falta de algún requisito para su obtención, se notificará mediante correo electrónico de esta circunstancia al proveedor, a efecto de que éste lo subsane en un plazo máximo de 15 días hábiles por la misma vía.

Etiqueta: PROCESS
Nota: 

**98.** `tecnm_cap16_distancia-0059` · academic · p. 9

> Mantenerse actualizado, a través de los diversos medios de comunicación o esquemas de capacitación, en todo lo relacionado con la disciplina, los contenidos de la (s) asignatura(s), y en cualquier tema de la(s) misma(s) de la (s) que está siendo tutor, con el fin de ofrecer una realimentación al estudiante.

Etiqueta: PROCESS
Nota: 

**99.** `profeco_distintivo_digital-0012` · commerce · p. 1

> Los presentes lineamientos tienen por objeto establecer los requisitos para obtención y uso del Distintivo Digital Profeco, el cual es una herramienta para generar confianza en los consumidores, mediante una compra segura en las transacciones efectuadas a través del uso de medios electrónicos, ópticos o de cualquier otra tecnología, que se otorga a los proveedores que respeten el marco jurídico de protección de los derechos de los consumidores, por lo que se crea un trámite para su obtención, mismo que podrá ser solicitado por los proveedores interesados en la obtención del Distintivo Digital Profeco.

Etiqueta: OTHER
Nota: 

**100.** `unam_reglamento_examenes-0179` · academic · p. 17

> Aprobadas en sesión del Consejo Universitario el día 30 de marzo de 2023.

Etiqueta: OTHER
Nota: 

**101.** `inegi_mp_2011-2344` · administrative · p. 216

> Todas las acciones orientadas a la estandarización y consolidación del marco normativo para las estadísticas económicas deberán contar con el aval de la DGEE, como condición previa a su aplicación por parte de las Direcciones Generales Adjuntas y de las Direcciones de área responsables de los proyectos a través de los cuales tendrá lugar la generación de las estadísticas económicas básicas.

Etiqueta: CONDITION
Nota: El aval de la DGEE se exige como condición previa para aplicar las acciones.

**102.** `nom035_stps_2018-0136` · standards · p. 6

> Para la prevención de los factores de riesgo psicosocial y la violencia laboral, así como para la promoción del entorno organizacional favorable, los centros de trabajo deberán: Realizar acciones que promuevan el sentido de pertenencia de los trabajadores a la organización; la capacitación para la adecuada realización de las tareas encomendadas; la definición precisa de responsabilidades para los miembros de la organización; la participación proactiva y comunicación entre sus integrantes; la distribución adecuada de cargas de trabajo, con jornadas laborales regulares conforme a la Ley Federal del Trabajo, y la evaluación y el reconocimiento del desempeño.

Etiqueta: RULE
Nota: 

**103.** `nom035_stps_2018-0229` · standards · p. 10

> trabajo para la identificación y análisis de los factores de riesgo psicosocial están validados conforme a lo siguiente:

Etiqueta: CONDITION
Nota: Fragmento de una condición sobre la validación de los instrumentos.

**104.** `ley_lfpc-1210` · legal · p. 114

> TERCERO.- El monto de la multa a que se refiere el artículo 25, fracción IV de la Ley Federal de Protección al Consumidor, se actualiza para quedar en la cantidad de $14,022.94.

Etiqueta: OTHER
Nota: 

**105.** `nom004_ssa3_2012-0411` · standards · p. 17

> En caso de reacciones adversas a la transfusión indicar su tipo y manejo, así como, los procedimientos para efecto de la investigación correspondiente

Etiqueta: PROCESS
Nota: 

**106.** `unam_reglamento_examenes-0134` · academic · p. 13

> Serán funciones del tutor para la titulación: Asesorar, supervisar y orientar el trabajo académico de titulación del estudiante;

Etiqueta: PROCESS
Nota: 

**107.** `tecnm_cap16_distancia-0027` · academic · p. 4

> Los estudiantes deben de acreditar las actividades complementarias de acuerdo al lineamiento vigente (ver CAPÍTULO 10), considerando actividades específicas de la modalidad.

Etiqueta: RULE
Nota: 

**108.** `unam_reglamento_examenes-0133` · academic · p. 13

> Serán funciones del tutor para la titulación: Asesorar al alumno en la elección de temas, orientaciones o especialidades de su área, así como en la opción de titulación que le sea más conveniente;

Etiqueta: PROCESS
Nota: 

**109.** `inegi_mp_2011-0321` · administrative · p. 33

> Espera junto con el departamento de Análisis Presupuestal el comunicado de la Dirección de Control y Análisis Presupuestal de la Dirección General de Administración para recabar observaciones y requisitos adicionales a ser considerados en el anteproyecto de presupuesto.

Etiqueta: PROCESS
Nota: 

**110.** `nom004_ssa3_2012-0270` · standards · p. 13

> Reporte de lesiones del paciente, en su caso;

Etiqueta: OTHER
Nota: 

**111.** `tecnm_cap08_movilidad-0037` · academic · p. 5

> En el caso de otras IES se aceptan los formatos que cada una utilice para autorizar a sus estudiantes en movilidad.

Etiqueta: EXCEPTION
Nota: Regla particular para otras instituciones de educación superior frente a los formatos generales.

**112.** `tecnm_cap05_evaluacion-0069` · academic · p. 9

> Incluir más variables en dichos casos de estudio.

Etiqueta: PROCESS
Nota: 

**113.** `unam_reglamento_examenes-0131` · academic · p. 13

> Los adicionales que, en su caso, establezca el consejo técnico o comité académico correspondiente.

Etiqueta: OTHER
Nota: Fragmento incompleto de una lista de elementos adicionales.

**114.** `unam_reglamento_examenes-0055` · academic · p. 6

> En el nivel de licenciatura, el título se expedirá, a petición del interesado, cuando haya acreditado en su totalidad el plan de estudios respectivo, realizado el servicio social y cumplido con alguna de las opciones de titulación propuestas en el artículo 20 de este reglamento.

Etiqueta: CONDITION
Nota: 

**115.** `nom030_stps_2009-0060` · standards · p. 3

> Exhibir a la autoridad del trabajo, cuando ésta así lo solicite, los documentos y registros que la presente Norma le obligue a elaborar o poseer.

Etiqueta: RULE
Nota: 

**116.** `unam_reglamento_inscripciones-0009` · academic · p. 2

> Artículo 4o.- Para ingresar al nivel de licenciatura el antecedente académico indispensable es el bachillerato, cumpliendo con lo prescrito en el artículo 8o. de este Reglamento.

Etiqueta: CONDITION
Nota: 

**117.** `profeco_contrato_empeno-0003` · commerce · p. 1

> ROGELIO CERDA PÉREZ, Procurador Federal del Consumidor, con fundamento en lo dispuesto en los artículos 1, 20, 24, fracciones I, XV y XXIV; 27, fracciones I, XI y XII; 65 Bis, 65 Bis 1, 65 Bis 2, 65 Bis 3, 65 Bis 4, 65 Bis 5, 65 Bis 6, 65 Bis 7, 85, 86, 86 Bis, 86 Ter y 87 Bis, todos de la Ley Federal de Protección al Consumidor; 41 y 48 del Reglamento de la Ley Federal de Protección al Consumidor; 8, fracciones III y VIII del Reglamento de la Procuraduría Federal del Consumidor y 4 de la Ley Federal de Procedimiento Administrativo, y CONSIDERANDO Que la Procuraduría Federal del Consumidor tiene funciones de autoridad administrativa, encargada de promover y proteger los derechos e intereses del consumidor, así como procurar la equidad y certeza jurídica en las relaciones entre proveedores y consumidores.

Etiqueta: OTHER
Nota: 

**118.** `nom004_ssa3_2012-0073` · standards · p. 6

> Los expedientes clínicos son propiedad de la institución o del prestador de servicios médicos que los genera, cuando éste, no dependa de una institución.

Etiqueta: OTHER
Nota: Enunciado declarativo sobre la propiedad de los expedientes, no formula una acción exigible.

**119.** `ley_lfpc-0276` · legal · p. 22

> Asimismo, supervisarán la operación de los sistemas de comercialización a que se refiere este precepto, pudiendo requerir para ello información y documentación a los proveedores, así como establecer las medidas preventivas y correctivas que correspondan.

Etiqueta: RULE
Nota: 

**120.** `inegi_mp_2011-1301` · administrative · p. 116

> ¿ Se encuentra presupuestado SI (Continúa a actividad 80) No (Continúa a actividad 90) No 02 117 MES.

Etiqueta: CONDITION
Nota: 

**121.** `inegi_mp_2011-0098` · administrative · p. 11

> La SCPEIDG apoyará a la DMG en las solicitudes que realiza la DISU, en el requerimiento del número de ejemplares de las publicaciones comercializables que requiera la DGEE;

Etiqueta: PROCESS
Nota: 

**122.** `nom004_ssa3_2012-0023` · standards · p. 4

> En ese sentido, se han considerado aquellos datos que se refieren a su identidad personal y los que proporciona en relación con su padecimiento; a todos ellos, se les considera información confidencial.

Etiqueta: OTHER
Nota: 

**123.** `nom251_ssa1_2009-0373` · standards · p. 18

> En el caso de que se utilicen trapos, éstos deben estar limpios, ser de colores claros y exclusivos para este fin.

Etiqueta: RULE
Nota: 

**124.** `tecnm_cap19_especialidades-0039` · academic · p. 6

> Plan(es) de estudio(s) afín(es) en los que se puede ofrecer la especialidad.

Etiqueta: OTHER
Nota: 

**125.** `unam_reglamento_examenes-0009` · academic · p. 2

> Artículo 3o.- La calificación aprobatoria se expresará en cada curso, prueba o examen, mediante los números 6, 7, 8, 9 y 10.

Etiqueta: RULE
Nota: 

**126.** `nom251_ssa1_2009-0202` · standards · p. 11

> Solo podrá reincorporarse a sus actividades hasta que se encuentre sana o estos signos hayan desaparecido.

Etiqueta: CONDITION
Nota: 

**127.** `tecnm_cap16_distancia-0076` · academic · p. 12

> Tiene el derecho de recibir la programación de actividades, rúbricas y demás instrumentos de evaluación de cada una de las asignaturas de su carga académica.

Etiqueta: RULE
Nota: 

**128.** `profeco_etica_ecommerce-0010` · commerce · p. 1

> Que de conformidad con el artículo 24, fracción IX BIS de la Ley Federal de Protección al Consumidor, es necesario difundir un Código de Ética respecto de las transacciones que celebren con consumidores a través del uso de medios electrónicos, ópticos o de cualquier otra tecnología, a fin de fortalecer el derecho a la información y a la transparencia, así como crear nuevos y mejores sistemas, con mecanismos que faciliten a los consumidores el acceso a bienes y servicios en mejores condiciones de mercado.

Etiqueta: OTHER
Nota: 

**129.** `profeco_contrato_empeno-0040` · commerce · p. 3

> GARANTÍA: Para garantizar el pago de este préstamo, EL CONSUMIDOR deja en garantía el bien que se describe a continuación:

Etiqueta: PROCESS
Nota: Describe la acción contractual mediante la cual se entrega un bien en garantía.

**130.** `profeco_distintivo_digital-0043` · commerce · p. 3

> Además de contar con la solicitud de registro mencionada en el artículo anterior, el proveedor deberá cumplir con los siguientes requisitos: Copia de la constancia vigente de su inscripción en el registro del Sistema de Información Empresarial Mexicano (SIEM), de la Secretaría de Economía;

Etiqueta: CONDITION
Nota: 

**131.** `profeco_contrato_empeno-0063` · commerce · p. 4

> Prenda: Bien mueble en el comercio de procedencia lícita entregado material o jurídicamente por “EL CONSUMIDOR” a “EL PROVEEDOR” para garantizar el pago del préstamo.

Etiqueta: OTHER
Nota: 

**132.** `tecnm_cap20_investigacion-0043` · academic · p. 7

> Completo colaboradores y en caso de contar con Profesores colaboradores de Tiempo Parcial el Curriculum Vitae en el formato establecido en el Anexo L.

Etiqueta: PROCESS
Nota: 

**133.** `nom030_stps_2009-0185` · standards · p. 11

> II.1.2.3 A brigadas de emergencia, cursos teórico prácticos de primeros auxilios.

Etiqueta: OTHER
Nota: Fragmento de una lista de capacitación dirigida a brigadas de emergencia.

**134.** `ley_lfpc-0209` · legal · p. 17

> Por venta a domicilio o fuera del establecimiento mercantil, mediata o indirecta, se entiende la que se proponga o lleve a cabo fuera del local o establecimiento del proveedor, incluidos el arrendamiento de bienes muebles y la prestación de servicios.

Etiqueta: OTHER
Nota: 

**135.** `ley_lfpc-1199` · legal · p. 113

> CUARTO.- El monto de la multa a que se refiere el artículo 126 de la Ley Federal de Protección al Consumidor, se actualiza para quedar en un mínimo de $336.05 y un máximo de $1’075,379.36.

Etiqueta: OTHER
Nota: 

**136.** `tecnm_cap19_especialidades-0016` · academic · p. 3

> El diploma que se emite corresponde a la especialidad donde está inscrito.

Etiqueta: OTHER
Nota: Describe una característica del diploma que se expide, no una obligación independiente.

**137.** `nom035_stps_2018-0180` · standards · p. 8

> El patrón tendrá la opción de contratar una unidad de verificación acreditada y aprobada, en los términos de la Ley Federal sobre Metrología y Normalización y su Reglamento, para verificar el grado de cumplimiento con esta Norma.

Etiqueta: RULE
Nota: 

**138.** `nom004_ssa3_2012-0341` · standards · p. 15

> Se precisan los procedimientos en el área de urgencias D5

Etiqueta: PROCESS
Nota: 

**139.** `nom035_stps_2018-0634` · standards · p. 34

> III.2 Para la aplicación del cuestionario deberán cumplirse, al menos, las condiciones siguientes: Después la aplicación del cuestionario deberá: Comprobar que la cantidad de cuestionarios entregados corresponda con la cantidad de cuestionarios respondidos, y que a su vez corresponda con el tamaño mínimo de la muestra.

Etiqueta: PROCESS
Nota: 

**140.** `nom004_ssa3_2012-0185` · standards · p. 10

> Cuantificación de sangrado, si lo hubo y en su caso transfusiones;

Etiqueta: OTHER
Nota: 

**141.** `nom035_stps_2018-0274` · standards · p. 12

> ü Los cuestionarios comprenden los factores enlistados en las dos viñetas inmediatas anteriores, conforme a dispuesto por los numerales 7.2 y 7.3 de esta Norma;

Etiqueta: CONDITION
Nota: Elemento de verificación sobre el contenido de los cuestionarios.

**142.** `nom004_ssa3_2012-0234` · standards · p. 12

> Señalamiento de los riesgos y beneficios esperados del acto médico autorizado;

Etiqueta: OTHER
Nota: Fragmento de una lista de información que debe señalarse en el documento.

**143.** `ley_lfpc-1111` · legal · p. 104

> TERCERO.- El monto de la multa a que se refiere en el artículo 25, fracción III de la Ley Federal de Protección al Consumidor, se actualiza para quedar en la cantidad de $10,422.79.

Etiqueta: OTHER
Nota: 

**144.** `tecnm_cap16_distancia-0068` · academic · p. 10

> Si la dinámica de la asignatura lo requiere, aplica y supervisa, de acuerdo con las indicaciones del docente asesor, las formas de evaluación del curso y las comunica a los estudiantes oportunamente.

Etiqueta: PROCESS
Nota: 

**145.** `tecnm_cap19_especialidades-0021` · academic · p. 4

> En lo que respecta al certificado de estudios lo debe expedir el Instituto origen a través del Departamento de Servicios Escolares o su equivalente en los Institutos Tecnológicos Descentralizados, donde se encuentra adscrito el estudiante, verificando que la especialidad esté registrada e incorporada al catálogo de especialidades del TecNM.

Etiqueta: RULE
Nota: 

**146.** `nom004_ssa3_2012-0379` · standards · p. 16

> Fecha y hora del ingreso/egreso hospitalario

Etiqueta: OTHER
Nota: 

**147.** `se_ingreso_personal-0204` · administrative · p. 21

> Cumple con los requisitos

Etiqueta: CONDITION
Nota: 

**148.** `inegi_mp_2011-1258` · administrative · p. 113

> (Continúa a actividad 90) No ¿Capacitación para operaciones especiales?

Etiqueta: CONDITION
Nota: 

**149.** `nom251_ssa1_2009-0146` · standards · p. 7

> No aceptar las materias primas enlistadas en la tabla No 1, cuando al corroborar sus características alguna de éstas corresponda a la de rechazo.

Etiqueta: RULE
Nota: La prohibición de aceptar materias primas es la cláusula principal; la condición determina cuándo se aplica.

**150.** `nom035_stps_2018-0134` · standards · p. 6

> Para la prevención de los factores de riesgo psicosocial y la violencia laboral, así como para la promoción del entorno organizacional favorable, los centros de trabajo deberán: Establecer acciones para la prevención de los factores de riesgo psicosocial que impulsen: el apoyo social, la difusión de la información y la capacitación;

Etiqueta: RULE
Nota: 
