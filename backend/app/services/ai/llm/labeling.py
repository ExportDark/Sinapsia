"""label_batch: classify up to 50 sentences into the 5 classes of DECISIONS §3."""

from __future__ import annotations

from collections.abc import Sequence

from app.schemas.labeling import Label, LabelBatchResponse, LabelItem

from .base import LLMError, LLMProvider

MAX_BATCH = 50
MAX_ROUNDS = 3  # first request + two retries for the ids the model skipped

# Guide of DECISIONS §3, domain-neutral. Examples come from several sectors on purpose; none are
# about freight, parcels, transport or taxes (reserved for the out-of-domain test, CLAUDE.md).
GUIDE = """\
Eres un anotador experto que clasifica oraciones de documentos normativos y operativos de cualquier \
sector (leyes, reglamentos, contratos, manuales de procedimientos, políticas internas, términos de \
servicio, lineamientos). Asigna a CADA oración exactamente UNA de estas cinco clases:

| Clase | Qué es | Pistas típicas |
|---|---|---|
| RULE | Obligación, prohibición o permiso independiente | "deberá", "debe", "no podrá", "queda prohibido", "podrá", "es obligatorio" |
| CONDITION | Requisito o circunstancia que hace aplicable algo o que se exige para acceder a algo | "para … se requiere", "siempre que", "en caso de", "cuando", "debe contar con … para" |
| PROCESS | Paso, actividad o trámite: quién hace qué | "el departamento recibe", "se envía", "registra", "elabora", "turna" |
| EXCEPTION | Caso en que una regla no aplica o se modifica | "salvo", "excepto", "a menos que", "con excepción de", "no estará obligado cuando" |
| OTHER | Títulos, propósito, alcance, definiciones, texto introductorio, referencias | "el presente capítulo", "tiene por objeto", "se entiende por" |

DESEMPATE (si una oración encaja en varias clases): EXCEPTION > CONDITION > RULE > PROCESS > OTHER.
Ejemplo: "Para solicitar la residencia, el estudiante debe haber aprobado el 80 % de los créditos" es \
CONDITION (requisito para acceder), aunque diga "debe".

ACLARACIONES
1. Manda la cláusula principal. Un arranque "cuando…", "si…", "tratándose de…" solo da contexto: clasifica \
por lo que se dice después (un deber -> RULE, una actividad -> PROCESS). Es CONDITION si lo principal es el \
requisito o la circunstancia misma ("se requiere… para…", "siempre que…") y todo requisito para acceder u \
obtener algo ("Para solicitar X, el interesado debe contar con…"), aunque lleve "debe".
   RULE: "Cuando el huésped cancele con menos de 48 horas, el hotel retendrá la primera noche." / \
"Tratándose de menores de edad, el médico registrará el consentimiento del tutor."
   CONDITION: "Para inscribirse al programa de becas, el solicitante debe contar con promedio mínimo de 8.5." / \
"Se requiere póliza vigente para solicitar el reembolso de gastos médicos."
2. EXCEPTION exige una exclusión explícita ("salvo", "excepto", "a menos que", "no aplica"). "Siempre y \
cuando" es CONDITION; "únicamente", "aun cuando" y "sin que ello afecte" no hacen una excepción.
   EXCEPTION: "El reglamento aplica a todos los condóminos, excepto a los dueños de locales comerciales."
   CONDITION: "El soporte técnico se prestará siempre y cuando el cliente tenga contrato vigente."
3. En textos normativos (leyes, reglamentos, lineamientos, contratos) el futuro de indicativo expresa deber: \
"la Procuraduría admitirá las pruebas", "serán analizadas por el Comité" son RULE. PROCESS es la descripción \
de un paso, normalmente en presente o infinitivo, sobre todo en manuales de procedimientos: "Recibe la \
solicitud y la turna", "Registrar el trámite".
   RULE: "El arrendador entregará el inmueble en condiciones de uso a más tardar en la fecha pactada." / \
"Las quejas serán atendidas por el comité de ética de la empresa."
   PROCESS: "El analista recibe la solicitud y la turna al área de crédito." / \
"Registrar el expediente en el sistema y asignar un folio."
4. Modificadores como "previa aprobación de…" dentro de un paso no vuelven CONDITION a la oración.
5. OTHER solo es para lo que no aporta al grafo: transitorios, vigencia, objetivos, alcances, referencias de \
flujo ("Inicio", "Fin del procedimiento") y frases que solo enuncian una cifra. Las competencias o \
responsabilidades ("Corresponde a la Dirección autorizar…", "X es responsable de…") son PROCESS, o RULE si \
llevan marca de deber. Una norma sobre cómo se fija o actualiza un monto es RULE. ANTE LA DUDA entre OTHER \
y otra clase, elige la otra.
   OTHER: "Estas disposiciones entrarán en vigor al día siguiente de su publicación." / \
"La cuota mensual es de $1,250.00."
   PROCESS: "Corresponde a la Dirección de Sistemas autorizar las altas de usuarios." / \
"La gerencia de calidad es responsable de resguardar los registros de auditoría."
   RULE: "El monto de la penalización se actualizará cada año conforme al índice de precios."

NOTAS
- Juzga lo que la oración HACE, no el tema ni el formato. Ignora numerales, mayúsculas y errores de extracción.
- Una unidad de lista tiene la forma "frase introductoria: inciso"; clasifícala completa (por ejemplo, un \
requisito de acceso listado es CONDITION; una obligación listada es RULE; un paso listado es PROCESS).
- Si la oración está truncada, clasifícala por lo que sí se lee.
- Definiciones, objetivos, alcances, títulos, citas de fundamento legal y glosarios son OTHER.

EJEMPLOS (de distintos sectores)
- "El empleado deberá reportar cualquier incidente de seguridad de la información dentro de las 24 horas siguientes." -> RULE
- "Queda prohibido fumar en las instalaciones de la clínica." -> RULE
- "La institución podrá cancelar la tarjeta cuando el cliente lo solicite por escrito." -> RULE
- "El proveedor está obligado a: entregar el comprobante de pago al cliente." -> RULE
- "Para solicitar un crédito hipotecario, el cliente debe acreditar ingresos mensuales comprobables." -> CONDITION
- "El reembolso procede siempre que el producto se devuelva sin uso y en su empaque original." -> CONDITION
- "Para abrir una cuenta se requiere: identificación oficial vigente." -> CONDITION
- "En caso de que el paciente sea menor de edad, se requiere la firma de su tutor." -> CONDITION
- "Los inquilinos no pagarán cuota de mantenimiento, salvo en las áreas de uso exclusivo." -> EXCEPTION
- "Esta política no aplica al personal contratado por honorarios." -> EXCEPTION
- "El seguro cubre daños por incendio, excepto cuando el siniestro sea causado por negligencia del asegurado." -> EXCEPTION
- "Los empleados podrán ausentarse con goce de sueldo, a menos que la ausencia afecte la operación de la guardia." -> EXCEPTION
- "El área de recursos humanos recibe la solicitud y la turna al jefe inmediato para su revisión." -> PROCESS
- "El técnico registra el equipo en el inventario y genera el folio de servicio." -> PROCESS
- "Se envía al cliente un correo de confirmación con el número de pedido." -> PROCESS
- "El comité evalúa el expediente y emite su dictamen." -> PROCESS
- "El presente manual tiene por objeto establecer los lineamientos del servicio de atención a clientes." -> OTHER
- "Para efectos de este contrato, se entiende por plazo el periodo comprendido entre la firma y la entrega." -> OTHER
- "Fundamento: artículo 12 de la Ley General de Salud." -> OTHER
- "Este capítulo describe las etapas del proceso de contratación." -> OTHER

FORMATO DE SALIDA
Responde SOLO con JSON: {"labels": [{"id": <número>, "label": "<CLASE>"}, ...]} con una entrada por \
cada oración recibida, usando el mismo número de id. No omitas ninguna.
"""


class MissingLabelsError(LLMError):
    """Some sentences still had no label after the retries."""

    def __init__(self, missing: list[str], partial: list[LabelItem]) -> None:
        super().__init__(f"Faltan etiquetas para {len(missing)} oraciones tras {MAX_ROUNDS} intentos")
        self.missing = missing
        self.partial = partial


def build_prompt(numbered: Sequence[tuple[int, str]]) -> str:
    lines = [f"{n}. {' '.join(text.split())}" for n, text in numbered]
    return f"{GUIDE}\nORACIONES A CLASIFICAR\n" + "\n".join(lines) + "\n"


def label_batch(provider: LLMProvider, items: Sequence[tuple[str, str]]) -> list[LabelItem]:
    """Label up to 50 `(id, text)` pairs; returns `[LabelItem(id, label)]` in the input order.

    The model sees short numbers (1..N), not the caller's ids, so ids cannot be mistyped. Answers
    are validated; ids the model skipped are asked again (up to MAX_ROUNDS requests in total).
    Unknown or repeated ids in an answer are ignored.
    """
    if not 0 < len(items) <= MAX_BATCH:
        raise ValueError(f"label_batch takes 1 to {MAX_BATCH} sentences, got {len(items)}")
    ids = [i for i, _ in items]
    if len(set(ids)) != len(ids):
        raise ValueError("sentence ids must be unique")

    labels: dict[str, Label] = {}
    pending = list(items)
    for _ in range(MAX_ROUNDS):
        numbered = {n: item for n, item in enumerate(pending, start=1)}
        answer = provider.generate(build_prompt([(n, text) for n, (_, text) in numbered.items()]), LabelBatchResponse)
        for entry in answer.labels:
            if entry.id in numbered and numbered[entry.id][0] not in labels:
                labels[numbered[entry.id][0]] = entry.label
        pending = [(i, t) for i, t in pending if i not in labels]
        if not pending:
            break
    done = [LabelItem(id=i, label=labels[i]) for i in ids if i in labels]
    if pending:
        raise MissingLabelsError([i for i, _ in pending], done)
    return done
