"""`is_noise`: the single noise function (DECISIONS §2). It errs toward "not noise"."""

import pytest

from app.services.ingestion.noise import is_noise


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        ("RFC remitente Domicilio", "too_short"),
        ("Descentralizados.", "too_short"),
        ("Es aceptado", "too_short"),  # short, has a verb but no closing mark
        ("Fin del procedimiento.", "too_short"),  # short, closed, but no verb
        ("Clave unidad", "too_short"),
        ("1 2 3 4 5 6 7", "digits_symbols"),
        ("x y z a b c d e", "table_row"),
        ("Total Distancia Recorrida Ubicación (Origen)", "no_verb_no_closing"),
        ("Número de permiso SICT", "no_verb_no_closing"),
        ("Control: SE-PR-O-710-04 Página: 3 de 7", "no_verb_no_closing"),
        ("FO-CON-02, Constancia de existencias.", "form_remnant"),  # form code, no verb
        ("S/N Subdirección de Departamento de trámite a modificar.", "form_remnant"),
        ("11 d)] Desempeño Extemporáneo_____% [Claus.", "form_remnant"),  # blank field, no verb
        ("Dirección de Administración de Remuneraciones.", "title_only"),  # heading with a period
        ("SFP: Secretaria de la Función Pública.", "title_only"),  # acronym glossary entry
    ],
)
def test_table_remnants_are_flagged(text: str, reason: str) -> None:
    assert is_noise(text) == (True, reason)


@pytest.mark.parametrize(
    "text",
    [
        "El estudiante deberá cursar la asignatura en modalidad presencial.",
        "Autoriza en el MAPE la solicitud de modificación al flujo de efectivo",  # step without period
        "No procede.",  # two words but a complete rule
        "Queda prohibido fumar.",
        "Realiza correcciones.",
        "Cuando determine la División de Estudios Profesionales, en colaboración con el coordinador, tomando en",  # cut condition
        "Salvo que el alumno cuente con autorización previa del comité académico del plantel",
        "Elabora propuesta de oficio",  # PROCESS step, verb first, no determiner
        "Aplicar las competencias en el uso de las Tecnologías de la Información y las Comunicaciones.",  # infinitive
        "Registrar el trámite en el sistema.",
        "Prohibido fumar en las instalaciones.",
        "El monto del préstamo se realizará en: Efectivo_______ o a la cuenta bancaria del consumidor.",  # blank, verb
        "NOM-179-SCFI-2016 establece los requisitos del servicio.",  # code first, has a verb
        "Queda prohibido el acceso a menores de edad.",
        "Turna oficio al área responsable",  # "turna" is a PROCESS cue in DECISIONS §3
        "Para tal efecto, con fundamento en el artículo 24, fracciones XI y XII, la PROFECO inició el "
        "13 de mayo de 2014, la celebración de acuerdos con: Empresa Uno",  # many numbers, still a sentence
        "Veranos científicos o de investigación;",
        "El monto será de $880.00 a $17,030.00 por cada infracción cometida.",
        "Si realizo la importación de mercancías por vía aérea, ¿quién debe emitir la factura?",
        "Para ingresar al programa se requiere haber aprobado el 80 % de los créditos",
    ],
)
def test_real_rules_are_not_flagged(text: str) -> None:
    assert is_noise(text) == (False, None)


def test_joined_list_units_are_not_flagged_just_for_being_short() -> None:
    assert is_noise("Requiere: CURP", is_list_unit=True) == (False, None)  # no closing mark, but a joined item
    assert is_noise("Requiere: CURP") == (True, "too_short")


def test_list_unit_that_is_really_a_table_row_is_still_flagged() -> None:
    assert is_noise("1 2 3 4 5 6 7", is_list_unit=True)[0] is True


INTRO = "Se requieren los siguientes documentos:"


@pytest.mark.parametrize(
    ("intro", "item"),
    [
        ("Requisitos:", "Acta de nacimiento"),  # no verb, no closing mark: still a real requirement
        ("Requisitos:", "Acta de Nacimiento"),  # Title Case is not a list of names
        ("Requisitos:", "Identificación Oficial Vigente"),
        ("Requisitos:", "CURP"),
        ("Requisitos:", "Constancia de Servicios (Original)"),  # a real document, not an acronym in parentheses
        ("Requisitos:", "Solicitud de Hoja Única de Servicio (Formato 1)"),
        ("Requisitos:", "Universidad Nacional Autónoma de México"),  # a name without entity marker is kept
        (INTRO, "Comprobante de domicilio no mayor a tres meses"),
        ("ABREVIATURAS:", "IPSP: Instrucciones de Pago de Servicios Personales"),  # glossary entry
        (
            "Puedes consultar mayor información en los siguientes sitios:",
            "Portal del sitio oficial: www.ejemplo.gob.mx",
        ),
        (INTRO, "Presentar el formato firmado ante la ventanilla;"),
        (INTRO, "Llenar el formato"),  # step without closing mark
    ],
)
def test_requirements_documents_and_steps_in_lists_are_never_noise(intro: str, item: str) -> None:
    assert is_noise(f"{intro} {item}", is_list_unit=True, list_intro=intro) == (False, None)


@pytest.mark.parametrize(
    "item",
    [
        "Instituto Politécnico Nacional (IPN)",
        "AT&T Comercialización Móvil, S. de R.L. de C.V.",
        "Asociación Mexicana de Museos y Centros de Ciencia y Tecnología, A.C. (AMMCCyT)",
        "Cámara Nacional de Comercio, Servicios y Turismo de Colima (CANACO-SERVYTUR Colima)",
        "No Conformidad y Acciones Correctivas (SE-PR-A-700-002)",
    ],
)
def test_a_list_of_proper_names_is_noise(item: str) -> None:
    intro = "que a la fecha han formalizado convenios con esta institución:"
    assert is_noise(f"{intro} {item}", is_list_unit=True, list_intro=intro) == (True, "proper_names")


@pytest.mark.parametrize(
    ("item", "reason"),
    [("003)", "digits_symbols"), ("A - 700", "digits_symbols"), ("7 12 3 40 5 6 8 9", "digits_symbols")],
)
def test_list_items_that_are_only_codes_are_noise(item: str, reason: str) -> None:
    intro = "Procedimientos:"
    assert is_noise(f"{intro} {item}", is_list_unit=True, list_intro=intro) == (True, reason)


def test_the_intro_does_not_dilute_or_trigger_the_item_checks() -> None:
    intro = "Para los efectos de los artículos 24, 25 y 26, fracciones XI y XII, del 13 de mayo de 2014:"
    assert is_noise(f"{intro} Presentar solicitud por escrito", is_list_unit=True, list_intro=intro) == (False, None)


def test_whitespace_does_not_change_the_result() -> None:
    assert is_noise("  El   alumno   deberá   inscribirse  en  tiempo.  ") == (False, None)
