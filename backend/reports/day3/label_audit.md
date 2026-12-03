# Auditoría de etiquetas de las clases escasas (día 3)

Revisé a ciegas, con la guía vigente (`GUIDE` en `labeling.py`, aclaraciones 1 a 11), las **59 EXCEPTION y 122 CONDITION reales** de train, sin ver mi etiqueta anterior. Para que no supiera que todas eran de esas dos clases, las mezclé al azar con **60 oraciones señuelo** reales de RULE, PROCESS y OTHER (20 de cada una). **No se cambió nada**: la decisión es tuya. Los números `#` son el orden de la revisión.

## Resumen

| clase anterior | oraciones | coinciden | cambiaría |
|---|---|---|---|
| EXCEPTION | 59 | 58 (98 %) | 1 (1 → OTHER) |
| CONDITION | 122 | 100 (82 %) | 22 (18 → OTHER, 3 → RULE, 1 → PROCESS) |

Control con los señuelos: coincidencia 54/60 (90 %), así que el acuerdo entre dos pasadas mías ronda el 90 %; los desacuerdos de abajo se leen contra esa referencia.

## Hallazgo principal: los nodos de decisión de diagramas de flujo

**17 de los 22 cambios de CONDITION son del mismo tipo**: resultados de una revisión en un diagrama de flujo de procedimientos administrativos ("La documentación es correcta", "No cumple con los requisitos", "El archivo no se cargó de manera correcta"). Todos son de `se_ingreso_personal` y `se_tramites_pago`, es decir, del dominio administrativo. La etiqueta anterior los marcó CONDITION porque cada uno es la condición que decide qué paso sigue. Al releer sin verla, la guía vigente dice que las "referencias de flujo" son OTHER (aclaración 5) y no tiene una regla para estos nodos, así que los puse OTHER. **Es un hueco de la guía, no un error claro de ninguna de las dos pasadas.**

Lo que cambia según lo que decidas:

- Si los pasas a OTHER: CONDITION real baja de 122 a 105 y el 100 % de lo que se pierde es administrativo. En administrative quedarían ~18 CONDITION (requisitos documentales y de ingreso).
- Si los dejas como CONDITION: conviene agregar una aclaración 12 a la guía ("resultado de una revisión o decisión en un diagrama de flujo, que condiciona el paso siguiente, es CONDITION"). Es general a cualquier manual de procedimientos con decisiones, y para el grafo de conocimiento una condición que ramifica el flujo sí aporta.
- Para el clasificador son oraciones cortas y muy repetidas (varias casi idénticas), que un modelo aprende con facilidad; no ayudan a distinguir las CONDITION de leyes y reglamentos.

## Cambios que haría (todas las clases escasas)

| # | id | etiqueta anterior | nueva | texto | razón |
|---|---|---|---|---|---|
| 4 | `tecnm_cap08_movilidad-0047` | CONDITION | OTHER | Programas de estudio de la institución de origen de las asignaturas a cursar. | Fragmento corto de una lista de documentos, sin requisito ni condición explícitos; por la regla 10 (fragmento) es OTHER. |
| 7 | `ley_lft_titulo3-0089` | CONDITION | RULE | Sólo en los casos en que esté imposibilitado para efectuar personalmente el cobro, el pago se hará a la persona que designe como apoderado mediante carta poder suscrita por dos testigos. | El arranque "Sólo en los casos en que…" da contexto; lo principal es un efecto ("el pago se hará a…"). Aclaración 1 y 11: RULE. |
| 10 | `ley_lfpc-0619` | CONDITION | RULE | Los convenios celebrados por las partes serán aprobados por la Procuraduría cuando no vayan en contra de la ley, y el acuerdo que los apruebe no admitirá recurso alguno. | Lo principal es una consecuencia ("serán aprobados por la Procuraduría"); "cuando no vayan en contra de la ley" es secundaria y la oración no es un requisito de acceso. RULE (aclaración 1). |
| 19 | `se_ingreso_personal-0204` | CONDITION | PROCESS | Cumple con los requisitos | Paso breve de un procedimiento ("Cumple con los requisitos" = verificar/continuar); sin marca de requisito para acceder. PROCESS o, como las demás de este tipo, OTHER; dudosa. |
| 62 | `se_ingreso_personal-0722` | CONDITION | OTHER | La documentación no es correcta | Nodo de decisión de un diagrama de flujo (resultado de una revisión). Por la guía vigente (aclaración 5) las referencias de flujo son OTHER; ver 'Hallazgo principal'. |
| 73 | `ley_lfpc-0977` | EXCEPTION | OTHER | El requisito previsto en la fracción II del artículo 620 del Código Federal de Procedimientos Civiles no será aplicable sino hasta después del primer año de entrada en vigor del presente Decreto. | No hay exclusión explícita de una regla: solo pospone la aplicación hasta una fecha (vigencia, aclaración 7). OTHER. |
| 74 | `se_tramites_pago-2035` | CONDITION | OTHER | La documentación está completa y cumple con los requisitos 6. | Nodo de decisión de un diagrama de flujo (resultado de una revisión). Por la guía vigente (aclaración 5) las referencias de flujo son OTHER; ver 'Hallazgo principal'. |
| 78 | `se_ingreso_personal-0426` | CONDITION | OTHER | El archivo se cargó de manera correcta | Nodo de decisión de un diagrama de flujo (resultado de una revisión). Por la guía vigente (aclaración 5) las referencias de flujo son OTHER; ver 'Hallazgo principal'. |
| 85 | `ley_lft_titulo3-0144` | CONDITION | RULE | Sólo en el caso de que ésta fuera impugnada por el patrón, se suspenderá el pago del reparto adicional hasta que la resolución quede firme, garantizándose el interés de los trabajadores. | Igual que #7: el arranque "Sólo en el caso de que…" es contexto y lo principal es un efecto ("se suspenderá el pago"). RULE. |
| 88 | `se_tramites_pago-0162` | CONDITION | OTHER | La documentación soporte no cumple con los requisitos establecidos 4. | Nodo de decisión de un diagrama de flujo (resultado de una revisión). Por la guía vigente (aclaración 5) las referencias de flujo son OTHER; ver 'Hallazgo principal'. |
| 91 | `se_ingreso_personal-1145` | CONDITION | OTHER | No cumple con los requisitos. | Nodo de decisión de un diagrama de flujo (resultado de una revisión). Por la guía vigente (aclaración 5) las referencias de flujo son OTHER; ver 'Hallazgo principal'. |
| 92 | `se_ingreso_personal-0725` | CONDITION | OTHER | La documentación es correcta | Nodo de decisión de un diagrama de flujo (resultado de una revisión). Por la guía vigente (aclaración 5) las referencias de flujo son OTHER; ver 'Hallazgo principal'. |
| 110 | `se_ingreso_personal-0424` | CONDITION | OTHER | El archivo no se cargó de manera correcta | Nodo de decisión de un diagrama de flujo (resultado de una revisión). Por la guía vigente (aclaración 5) las referencias de flujo son OTHER; ver 'Hallazgo principal'. |
| 120 | `se_tramites_pago-0060` | CONDITION | OTHER | La documentación soporte no cumple con los requisitos o los criterios de resolución o la captura es incorrecta | Nodo de decisión de un diagrama de flujo (resultado de una revisión). Por la guía vigente (aclaración 5) las referencias de flujo son OTHER; ver 'Hallazgo principal'. |
| 121 | `se_tramites_pago-1968` | CONDITION | OTHER | La información es consistente y cumple con los requisitos normativos | Nodo de decisión de un diagrama de flujo (resultado de una revisión). Por la guía vigente (aclaración 5) las referencias de flujo son OTHER; ver 'Hallazgo principal'. |
| 132 | `se_tramites_pago-0166` | CONDITION | OTHER | La documentación soporte cumple con los requisitos establecidos 6. | Nodo de decisión de un diagrama de flujo (resultado de una revisión). Por la guía vigente (aclaración 5) las referencias de flujo son OTHER; ver 'Hallazgo principal'. |
| 148 | `se_ingreso_personal-0412` | CONDITION | OTHER | Las cantidades por concepto no son correctas | Nodo de decisión de un diagrama de flujo (resultado de una revisión). Por la guía vigente (aclaración 5) las referencias de flujo son OTHER; ver 'Hallazgo principal'. |
| 152 | `se_tramites_pago-0197` | CONDITION | OTHER | La documentación soporte no cumple con los requisitos establecidos 12. | Nodo de decisión de un diagrama de flujo (resultado de una revisión). Por la guía vigente (aclaración 5) las referencias de flujo son OTHER; ver 'Hallazgo principal'. |
| 162 | `se_ingreso_personal-0399` | CONDITION | OTHER | Los movimientos reportados en la Pre nómina no son correctos | Nodo de decisión de un diagrama de flujo (resultado de una revisión). Por la guía vigente (aclaración 5) las referencias de flujo son OTHER; ver 'Hallazgo principal'. |
| 165 | `se_ingreso_personal-1148` | CONDITION | OTHER | Cumple con los requisitos. | Nodo de decisión de un diagrama de flujo (resultado de una revisión). Por la guía vigente (aclaración 5) las referencias de flujo son OTHER; ver 'Hallazgo principal'. |
| 175 | `se_tramites_pago-1965` | CONDITION | OTHER | La información no es consistente o no cumple con los requisitos normativos | Nodo de decisión de un diagrama de flujo (resultado de una revisión). Por la guía vigente (aclaración 5) las referencias de flujo son OTHER; ver 'Hallazgo principal'. |
| 181 | `se_ingreso_personal-0627` | CONDITION | OTHER | Cumple con los requisitos y es correcta | Nodo de decisión de un diagrama de flujo (resultado de una revisión). Por la guía vigente (aclaración 5) las referencias de flujo son OTHER; ver 'Hallazgo principal'. |
| 211 | `se_tramites_pago-0212` | CONDITION | OTHER | La documentación soporte no cumple con los requisitos establecidos23. | Nodo de decisión de un diagrama de flujo (resultado de una revisión). Por la guía vigente (aclaración 5) las referencias de flujo son OTHER; ver 'Hallazgo principal'. |

## Desacuerdos en los señuelos (solo informativo)

| # | id | etiqueta anterior | mi etiqueta a ciegas | texto |
|---|---|---|---|---|
| 12 | `ley_lft_titulo3-0149` | OTHER | RULE | No se consideran como parte de él las gratificaciones, percepciones y demás prestaciones a que se refiere el artículo 84, ni las sumas que perciba el trabajador por concepto de trabajo extraordinario. |
| 39 | `tecnm_cap05_evaluacion-0068` | PROCESS | OTHER | Inferir comportamientos o consecuencias de los fenómenos o problemas en estudio. |
| 53 | `tecnm_cap19_especialidades-0049` | PROCESS | OTHER | El oficio que certifica el registro e incorporación al catálogo de especialidades para las Instituciones adscritas al TecNM, es el que emite y firma la Dirección de Docencia e Innovación Educativa del TecNM. |
| 99 | `tecnm_cap05_evaluacion-0134` | OTHER | CONDITION | 5.4.5.4 y que no sean en cursos de repetición o especial. |
| 100 | `ley_lfpc-0533` | RULE | CONDITION | oral, telefónica, electrónica o por cualquier otro medio cumpliendo con los siguientes requisitos: Las asociaciones u organizaciones de consumidores que presenten reclamaciones grupales deberán acreditar, además: Que la … |
| 102 | `ley_lfpc-0840` | RULE | OTHER | Las operaciones derivadas de los sistemas de comercialización a que se refiere el artículo 63 de la ley, que se hubieren llevado a cabo en fecha anterior a la entrada en vigor del presente Decreto, les continuarán siendo… |

## Otras observaciones

- **EXCEPTION está limpia:** 58 de 59 coinciden, y la que cambiaría (#73) es una vigencia. Las que antes me parecieron dudosas ("Asimismo, el consumidor podrá exigir… salvo que…", "Los procedimientos en trámite… continuarán…, salvo que las partes opten…") sí traen un "salvo que" explícito, así que según la guía son EXCEPTION. El problema de EXCEPTION no es de etiquetas.
- **Zona gris de "siempre y cuando":** puse CONDITION a todas las que la llevan al final (aclaración 2 y 11), igual que la etiqueta anterior. Solo #7, #10 y #85 las pasaría a RULE, y esas ni siquiera llevan "siempre": llevan "sólo en los casos…" o "cuando…".
- **Límite de la revisión a ciegas:** soy el mismo modelo que etiquetó, con la misma guía; esto detecta inconsistencias, no errores sistemáticos de criterio. Tu revisión humana de la prueba sigue siendo la referencia independiente.
