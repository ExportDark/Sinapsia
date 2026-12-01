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
        "Elabora propuesta de oficio",  # PROCESS step, verb first, no determiner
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


def test_whitespace_does_not_change_the_result() -> None:
    assert is_noise("  El   alumno   deberá   inscribirse  en  tiempo.  ") == (False, None)
