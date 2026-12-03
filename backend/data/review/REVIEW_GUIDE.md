# Guía de revisión de etiquetas (prueba, a ciegas)

Abre `test_review.csv` y llena **`human_label`** en **todas** las filas con una de estas cinco clases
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
