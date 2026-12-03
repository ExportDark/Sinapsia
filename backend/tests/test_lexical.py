"""Lexical flags: general Spanish connectors, binary, one row per text."""

from app.services.ai.neural_network.lexical import FLAG_NAMES, lexical_features


def flags(text: str) -> set[str]:
    row = lexical_features([text])[0]
    return {name for name, v in zip(FLAG_NAMES, row, strict=True) if v}


def test_exception_and_requirement_markers():
    assert "exc_salvo" in flags("Los inquilinos no pagarán cuota, salvo en las áreas de uso exclusivo.")
    assert "exc_no_aplica" in flags("Esta política no aplica al personal contratado por honorarios.")
    assert "req_siempre" in flags("El soporte se prestará siempre y cuando el cliente tenga contrato vigente.")
    assert "req_requisito" in flags("Para abrir una cuenta se requiere identificación oficial vigente.")


def test_duty_permission_and_process_markers():
    assert {"duty", "future"} <= flags("El empleado deberá reportar cualquier incidente de seguridad.")
    assert "permission" in flags("Los socios podrán solicitar la devolución de sus aportaciones.")
    assert "step_verb_start" in flags("Recibe la solicitud y la turna al área de crédito.")
    assert "step_infinitive_start" in flags("Registrar el expediente en el sistema.")


def test_plain_text_has_no_flags_and_shape_is_stable():
    assert flags("El presente manual tiene por objeto describir el servicio.") == set()
    out = lexical_features(["a", "b", "c"])
    assert out.shape == (3, len(FLAG_NAMES)) and out.dtype.name == "float32"
