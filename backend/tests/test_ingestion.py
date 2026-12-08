"""Ingestion: cleaning, segmentation, lists, chunks and persistence (hard cases first)."""

import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import create_db_engine, init_db
from app.models import Chunk, Document, Sentence
from app.services.ingestion.chunking import build_chunks
from app.services.ingestion.cleaning import clean_pages
from app.services.ingestion.segmentation import SectionSlice, Unit, segment, split_sentences
from app.services.ingestion.service import ingest_text, save_ingested


def units_of(pages: list[list[str]], section: SectionSlice | None = None) -> list[Unit]:
    return segment(clean_pages(pages), section)


def texts(units: list[Unit]) -> list[str]:
    return [u.text for u in units]


# ------------------------------------------------------------------ abbreviations


def test_abbreviations_do_not_split_sentences() -> None:
    text = (
        "Conforme al Art. 5, fracc. IV, el Lic. Pérez dijo que, p. ej., el No. 12 aplica. "
        "El Ing. J. García firmó el acta. ¿Quién lo revisó? Nadie."
    )
    assert split_sentences(text) == [
        "Conforme al Art. 5, fracc. IV, el Lic. Pérez dijo que, p. ej., el No. 12 aplica.",
        "El Ing. J. García firmó el acta.",
        "¿Quién lo revisó?",
        "Nadie.",
    ]


def test_company_suffix_and_etc_still_split_at_sentence_end() -> None:
    text = "Contrate con Distribuidora Norte S.A. de C.V. Los pagos incluyen cuotas, etc. Cada pago se registra."
    assert split_sentences(text) == [
        "Contrate con Distribuidora Norte S.A. de C.V.",
        "Los pagos incluyen cuotas, etc.",
        "Cada pago se registra.",
    ]


def test_decimals_and_dates_are_not_split() -> None:
    assert split_sentences("El monto es de 3.5 por ciento desde el 04-02-2004. Aplica siempre.") == [
        "El monto es de 3.5 por ciento desde el 04-02-2004.",
        "Aplica siempre.",
    ]


# ------------------------------------------------------------------ lists


def test_lettered_list_joins_each_item_with_its_intro() -> None:
    pages = [
        [
            "El solicitante deberá presentar:\na) acta de nacimiento;\nb) comprobante de domicilio;\nc) identificación oficial."
        ]
    ]
    units = units_of(pages)
    assert texts(units) == [
        "El solicitante deberá presentar: acta de nacimiento;",
        "El solicitante deberá presentar: comprobante de domicilio;",
        "El solicitante deberá presentar: identificación oficial.",
    ]
    assert all(u.is_list_unit for u in units)


def test_roman_list_across_blocks_with_item_marker_alone_on_its_line() -> None:
    # LFT layout: the marker is alone on its line and each item is its own block.
    pages = [
        [
            "Queda prohibido a los patrones: \n",
            "I.  \nExigir la compra de bienes; \n \nII.  \nRetener el salario por concepto de multa. \n",
            "Esta prohibición rige en todo el país. \n",
        ]
    ]
    got = units_of(pages)
    assert texts(got) == [
        "Queda prohibido a los patrones: Exigir la compra de bienes;",
        "Queda prohibido a los patrones: Retener el salario por concepto de multa.",
        "Esta prohibición rige en todo el país.",
    ]
    assert [u.is_list_unit for u in got] == [True, True, False]


def test_nested_list_keeps_both_levels_of_context() -> None:
    pages = [["Se requiere:\nI. Presentar documentos:\na) acta;\nb) CURP;\nII. Pagar la cuota."]]
    assert texts(units_of(pages)) == [
        "Se requiere: Presentar documentos: acta;",
        "Se requiere: Presentar documentos: CURP;",
        "Se requiere: Pagar la cuota.",
    ]


def test_list_continues_across_a_page_break() -> None:
    pages = [
        [["Son causas de rescisión:\nI. Faltar sin aviso;"][0]],
        ["II. Presentarse en estado de embriaguez;\nIII. Revelar secretos."],
    ]
    assert texts(units_of(pages)) == [
        "Son causas de rescisión: Faltar sin aviso;",
        "Son causas de rescisión: Presentarse en estado de embriaguez;",
        "Son causas de rescisión: Revelar secretos.",
    ]


def test_long_introduction_is_trimmed_to_its_last_clauses() -> None:
    clauses = [f"con fundamento en la atribución número {n} de la ley" for n in range(1, 12)]
    long_intro = "Para tal efecto, " + ", ".join(clauses) + ", la autoridad inició la celebración de acuerdos con:"
    assert len(long_intro) > 400
    pages = [
        [f"Primero se explica el contexto general del acuerdo. {long_intro} \na) Empresa Uno; \nb) Empresa Dos. \n"]
    ]
    got = units_of(pages)
    assert [u.text for u in got if not u.is_list_unit] == ["Primero se explica el contexto general del acuerdo."]
    items = [u for u in got if u.is_list_unit]
    assert len(items) == 2
    intro = items[0].list_intro
    assert intro is not None and len(intro) <= 250 and items[1].list_intro == intro
    assert intro.endswith("la autoridad inició la celebración de acuerdos con:")
    assert _starts_at_a_clause(long_intro, intro)
    assert [u.text for u in items] == [f"{intro} Empresa Uno;", f"{intro} Empresa Dos."]


def test_short_introduction_is_kept_whole_and_plain_sentences_have_no_list_intro() -> None:
    got = units_of(
        [
            [
                "Se requiere: \nI. Presentar documentos; \nII. Pagar la cuota. \n",
                "Este trámite aplica a todos los alumnos. \n",
            ]
        ]
    )
    assert [(u.list_intro, u.is_list_unit) for u in got] == [
        ("Se requiere:", True),
        ("Se requiere:", True),
        (None, False),
    ]


def _starts_at_a_clause(original: str, tail: str) -> bool:
    """`tail` is the end of `original` and begins right after ',' ';' ':' (or at its start)."""
    assert original.endswith(tail)
    cut = len(original) - len(tail)
    return cut == 0 or (original[cut - 1] == " " and original[cut - 2] in ",;:")


@pytest.mark.parametrize("separator", [", ", "; ", ": "])
def test_long_introduction_always_starts_at_the_beginning_of_a_clause(separator: str) -> None:
    clauses = [f"respecto de la obligación número {n} del reglamento interno" for n in range(1, 10)]
    original = separator.join(clauses) + ", se deberán cumplir los siguientes requisitos:"
    assert len(original) > 400
    got = units_of([[f"{original} \na) Primero; \nb) Segundo. \n"]])
    intro = got[0].list_intro
    assert intro is not None and len(intro) <= 250
    assert intro.endswith("se deberán cumplir los siguientes requisitos:")
    assert _starts_at_a_clause(original, intro)
    assert len(original) - len(intro) > 0  # something was actually cut


def test_a_single_clause_longer_than_the_limit_is_kept_whole_not_cut_by_characters() -> None:
    clause = " ".join(f"palabra{n}" for n in range(80)) + " con:"
    got = units_of([[f"{clause} \na) Uno; \nb) Dos. \n"]])
    assert len(clause) > 250 and got[0].list_intro == clause


def test_only_the_last_sentence_of_an_introduction_is_used() -> None:
    got = units_of(
        [
            [
                "Esta sección describe el alcance general del manual. Los alumnos deberán presentar: \na) Acta; \nb) CURP. \n"
            ]
        ]
    )
    assert [u.list_intro for u in got if u.is_list_unit] == ["Los alumnos deberán presentar:"] * 2


def test_inline_items_in_pasted_text_are_split() -> None:
    result = ingest_text("El alumno debe entregar: a) el informe; b) la bitácora; c) la carta de término.")
    assert [u.text for u in result.units] == [
        "El alumno debe entregar: el informe;",
        "El alumno debe entregar: la bitácora;",
        "El alumno debe entregar: la carta de término.",
    ]


def test_marker_without_intro_becomes_plain_sentence() -> None:
    assert texts(units_of([["a) Revisar el reglamento interno del plantel."]])) == [
        "Revisar el reglamento interno del plantel."
    ]


# ------------------------------------------------------------------ cleaning


def _page(n: int, body: str) -> list[str]:
    return [
        "Manual de Lineamientos Académicos del Sistema \n",
        f"{body} \n",
        f"Página {n} de 6 \n",
    ]


def test_repeated_header_and_footer_and_page_numbers_are_removed() -> None:
    subjects = ["reporte", "informe", "proyecto", "resumen", "cartel", "ensayo"]
    pages = [_page(i, f"El estudiante entregará el {s} correspondiente al asesor.") for i, s in enumerate(subjects, 1)]
    cleaned = clean_pages(pages)
    flat = [line for page in cleaned for block in page for line in block]
    assert not any("Manual de Lineamientos" in ln or "Página" in ln for ln in flat)
    assert len(flat) == 6
    assert texts(segment(cleaned))[0] == "El estudiante entregará el reporte correspondiente al asesor."


def test_repeated_line_is_kept_when_document_is_too_short_to_judge() -> None:
    pages = [["Aviso importante para todos los alumnos del plantel \n", "Cada alumno debe inscribirse. \n"]] * 2
    flat = [ln for page in clean_pages(pages) for blk in page for ln in blk]
    assert flat.count("Aviso importante para todos los alumnos del plantel") == 2


def test_reform_notes_are_removed_including_chained_and_wrapped_ones() -> None:
    pages = [
        [
            "Artículo 12.- El proveedor informará el precio total. \n",
            "Párrafo reformado DOF 04-02-2004 \n",
            "V.  \nEntregar el comprobante al consumidor; \n",
            "Fracción adicionada DOF 29-05-2000. Reformada DOF 04-02-2004, 19-08-2010 \n",
            "Artículo reformado DOF 24-04-1972, \n07-01-1982 \n",
            "Fe de erratas DOF 03-07-2015 \n",
            "Artículo 13.- Se aplicará la sanción correspondiente. \n",
        ]
    ]
    flat = [ln for blk in clean_pages(pages)[0] for ln in blk]
    assert not any("DOF" in ln or "07-01-1982" in ln for ln in flat)
    assert any(ln.startswith("Artículo 13.-") for ln in flat)


def test_a_sentence_that_mentions_the_dof_is_not_a_note() -> None:
    line = "Los acuerdos se publicarán en el DOF dentro de los diez días siguientes."
    assert [ln for blk in clean_pages([[line]])[0] for ln in blk] == [line]


def test_hyphenated_word_split_at_line_end_is_rejoined() -> None:
    assert texts(units_of([["El estudiante presentará su informe de resi-\ndencia profesional al asesor."]])) == [
        "El estudiante presentará su informe de residencia profesional al asesor."
    ]


def test_paragraph_split_by_a_page_break_is_merged() -> None:
    pages = [
        ["El comité evaluará los proyectos presentados por los alumnos y emitirá su \n"],
        ["dictamen en un plazo no mayor a diez días hábiles. \n"],
    ]
    got = units_of(pages)
    assert texts(got) == [
        "El comité evaluará los proyectos presentados por los alumnos y emitirá su dictamen en un plazo no mayor a diez días hábiles."
    ]
    assert got[0].page == 1


def test_block_cut_mid_sentence_before_a_capitalized_word_is_merged() -> None:
    # PyMuPDF splits justified paragraphs into small blocks: "…Institutos Tecnológicos" / "Descentralizados, …".
    pages = [
        [
            "12.4.1.4 La Subdirección Académica es responsable de operar el programa en los \nInstitutos Tecnológicos \n",
            "Descentralizados, así como de evaluar sus resultados. \n",
            "12.4.1.5 El Departamento Académico asigna a los asesores internos. \n",
        ]
    ]
    assert texts(units_of(pages)) == [
        "La Subdirección Académica es responsable de operar el programa en los Institutos Tecnológicos Descentralizados, así como de evaluar sus resultados.",
        "El Departamento Académico asigna a los asesores internos.",
    ]


def test_one_line_paragraph_cut_mid_sentence_is_merged_but_short_titles_are_not() -> None:
    cut = [
        [
            "12.4.1.7 El proyecto de Residencia Profesional debe ser autorizado por el (la) \n",
            "Subdirector(a) Académico(a) del Instituto. \n",
        ]
    ]
    assert texts(units_of(cut)) == [
        "El proyecto de Residencia Profesional debe ser autorizado por el (la) Subdirector(a) Académico(a) del Instituto."
    ]
    title = [["Competencias previas \n", "El estudiante demostrará lo aprendido. \n"]]
    assert texts(units_of(title)) == ["Competencias previas", "El estudiante demostrará lo aprendido."]


def test_one_line_heading_is_not_glued_to_the_next_paragraph() -> None:
    pages = [
        [
            "Glosa de la documentación que remiten las Representaciones Comerciales \n",
            "El área revisará los documentos recibidos. \n",
        ]
    ]
    assert texts(units_of(pages)) == ["El área revisará los documentos recibidos."]


def test_definition_items_without_final_period_are_not_merged() -> None:
    pages = [
        [
            "Adolescentes: Son las personas de entre doce y dieciocho años \nde edad cumplidos \n",
            "Proveedor: Persona física o moral que ofrece bienes y servicios \nal consumidor final \n",
        ]
    ]
    assert len(units_of(pages)) == 2


def test_symbol_font_bullets_and_labeled_page_numbers() -> None:
    subjects = ["uno", "dos", "tres", "cuatro"]
    pages = [
        [
            f"Los documentos de {s} se conservarán por cinco años: \n",
            f" Finiquito del contrato de {s}; \n",
            f" Acuse de recibo de {s}. \n",
            f"Página: {i} de 4 \n",
        ]
        for i, s in enumerate(subjects, 1)
    ]
    got = texts(units_of(pages))
    assert got[:2] == [
        "Los documentos de uno se conservarán por cinco años: Finiquito del contrato de uno;",
        "Los documentos de uno se conservarán por cinco años: Acuse de recibo de uno.",
    ]
    assert not any("Página" in t for t in got)


# ------------------------------------------------------------------ numerals, headings, slicing


def test_section_numeral_moves_to_metadata() -> None:
    got = units_of([["12.4.1.7   El alumno entregará el informe final. Será evaluado por el asesor."]])
    assert [(u.text, u.section_ref) for u in got] == [
        ("El alumno entregará el informe final.", "12.4.1.7"),
        ("Será evaluado por el asesor.", "12.4.1.7"),
    ]


def test_decimal_at_paragraph_start_is_not_a_section_numeral() -> None:
    got = units_of([["5.2 por ciento del presupuesto se destinará a becas."]])
    assert got[0].section_ref is None
    assert got[0].text.startswith("5.2 por ciento")


def test_headings_are_not_sentences_but_become_section_title() -> None:
    pages = [
        [
            "CAPITULO III \nHabitaciones para los trabajadores \n \nArtículo 136.- Toda empresa deberá proporcionar vivienda cómoda e higiénica. \n"
        ]
    ]
    assert units_of(pages) == [
        Unit(
            "Toda empresa deberá proporcionar vivienda cómoda e higiénica.",
            1,
            section_ref="Art. 136",
            section_title="CAPITULO III / Habitaciones para los trabajadores",
        )
    ]


def test_section_slice_keeps_only_the_requested_title() -> None:
    pages = [
        [
            "TITULO SEGUNDO \nRelaciones individuales \n",
            "Artículo 20.- Se entiende por relación de trabajo la prestación de un servicio. \n",
        ],
        [
            "TITULO TERCERO \nCondiciones de trabajo \n",
            "Artículo 56.- Las condiciones de trabajo no podrán ser inferiores a las legales. \n",
        ],
        [
            "TITULO CUARTO \nDerechos y obligaciones \n",
            "Artículo 132.- Son obligaciones de los patrones cumplir las normas. \n",
        ],
    ]
    section = SectionSlice(start=r"^TITULO\s+TERCERO\s*$", end=r"^TITULO\s+CUARTO\s*$")
    got = units_of(pages, section)
    assert [(u.text, u.section_ref, u.section_title) for u in got] == [
        (
            "Las condiciones de trabajo no podrán ser inferiores a las legales.",
            "Art. 56",
            "TITULO TERCERO / Condiciones de trabajo",
        )
    ]


def test_section_slice_fails_loudly_when_heading_is_missing() -> None:
    with pytest.raises(ValueError):
        units_of(
            [["Texto cualquiera sin encabezados de título. \n"]],
            SectionSlice(start=r"^TITULO TERCERO$", end=r"^TITULO CUARTO$"),
        )


# ------------------------------------------------------------------ article prefix -> section_ref


@pytest.mark.parametrize(
    ("prefix", "ref"),
    [
        ("Artículo 61.-", "Art. 61"),
        ("Art. 61.", "Art. 61"),
        ("ARTÍCULO 61", "Art. 61"),
        ("ARTÍCULO 73 TER.-", "Art. 73 TER"),
        ("Artículo 56 Bis.-", "Art. 56 Bis"),
        ("ARTÍCULO 76 BIS 1.-", "Art. 76 BIS 1"),
        ("Artículo 29-A.-", "Art. 29-A"),
    ],
)
def test_article_prefix_leaves_the_text_and_goes_to_section_ref(prefix: str, ref: str) -> None:
    got = units_of([[f"{prefix} La jornada máxima de trabajo será de ocho horas diarias."]])
    assert [(u.text, u.section_ref) for u in got] == [("La jornada máxima de trabajo será de ocho horas diarias.", ref)]


def test_a_sentence_that_cites_an_article_keeps_its_text() -> None:
    text = "Artículo 5 de la Ley establece que los alumnos deberán inscribirse en tiempo."
    assert [(u.text, u.section_ref) for u in units_of([[text]])] == [(text, None)]


def test_article_label_on_its_own_line_or_block_is_joined_to_its_paragraph() -> None:
    same_block = units_of([["ARTÍCULO 61 \nEl alumno deberá entregar el informe final. \n"]])
    own_block = units_of([["ARTÍCULO 61 \n", "El alumno deberá entregar el informe final. \n"]])
    expected = [("El alumno deberá entregar el informe final.", "Art. 61")]
    assert [(u.text, u.section_ref) for u in same_block] == expected
    assert [(u.text, u.section_ref) for u in own_block] == expected


def test_article_ref_goes_to_list_units_and_is_not_inherited_by_the_next_paragraph() -> None:
    pages = [
        [
            "Artículo 98.- Se entiende por visita lo siguiente: \nI. Revisar los documentos; \nII. Levantar el acta. \n",
            "Esta definición aplica en todo el territorio nacional. \n",
        ]
    ]
    got = units_of(pages)
    assert [(u.text, u.section_ref, u.is_list_unit) for u in got] == [
        ("Se entiende por visita lo siguiente: Revisar los documentos;", "Art. 98", True),
        ("Se entiende por visita lo siguiente: Levantar el acta.", "Art. 98", True),
        ("Esta definición aplica en todo el territorio nacional.", None, False),
    ]


# ------------------------------------------------------------------ end-of-line hyphens


def test_hyphen_before_a_non_word_is_kept_as_a_dash() -> None:
    pages = [
        [
            "El estudiante podrá reingresar, de acuerdo con el Comité Académico- \nsiempre y cuando el Instituto cuente con recursos. \n"
        ]
    ]
    assert texts(units_of(pages)) == [
        "El estudiante podrá reingresar, de acuerdo con el Comité Académico – siempre y cuando el Instituto cuente con recursos."
    ]


def test_hyphen_inside_a_known_word_is_joined_even_with_a_space() -> None:
    wrapped = units_of([["El proce-\ndimiento de residencia profesional es obligatorio. \n"]])
    spaced = units_of([["El proce- dimiento de residencia profesional es obligatorio. \n"]])
    assert texts(wrapped) == texts(spaced) == ["El procedimiento de residencia profesional es obligatorio."]


def test_joined_word_is_accepted_if_it_appears_elsewhere_in_the_document() -> None:
    other = "El zarpaltec es un término propio de este manual. \n"
    cut = "Todo zarpal-\ntec requiere autorización previa. \n"
    assert "zarpaltec requiere" in texts(units_of([[other, cut]]))[1]
    assert "zarpal – tec requiere" in texts(units_of([[cut]]))[0]


def test_real_compound_hyphens_inside_a_line_are_untouched() -> None:
    assert texts(units_of([["El informe socio-económico se entregará al asesor interno. \n"]])) == [
        "El informe socio-económico se entregará al asesor interno."
    ]


# ------------------------------------------------------------------ repeated headers


def _flat(pages: list[list[list[str]]]) -> list[str]:
    return [line for page in pages for block in page for line in block]


_WORDS = ["alfa", "beta", "gamma", "delta", "épsilon", "zeta", "eta", "theta", "iota", "kappa"]


def test_header_repeated_on_three_pages_is_removed_even_below_half_the_pages() -> None:
    header = "Manual de operación interna del plantel \n"
    pages = [
        [
            header if i < 3 else f"Aviso especial número {w} \n",
            f"El estudiante entregará el documento {w} al asesor. \n",
        ]
        for i, w in enumerate(_WORDS)
    ]
    flat = _flat(clean_pages(pages))
    assert not any("Manual de operación" in ln for ln in flat)
    assert sum("Aviso especial" in ln for ln in flat) == 7


def test_header_with_repeated_prefix_and_changing_end_is_removed() -> None:
    pages = [
        [
            f"Procedimiento: Gestión del trámite {w} \n",
            f"Control: SE-PR-O-7{i}-0{i} \n",
            f"MANUAL DE PROCEDIMIENTOS {w.upper()} \n",
            f"El estudiante entregará el documento {w} al asesor. \n",
        ]
        for i, w in enumerate(_WORDS)
    ]
    flat = _flat(clean_pages(pages))
    assert len(flat) == 10 and all(ln.startswith("El estudiante entregará") for ln in flat)


def test_wrapped_header_block_is_removed_with_its_continuation_line() -> None:
    pages = [
        [
            f"Procedimiento: Gestión de autorización de trámites de los \nFideicomisos {w} del sector \n",
            f"El estudiante entregará el documento {w} al asesor. \n",
        ]
        for w in _WORDS
    ]
    assert not any("Fideicomisos" in ln or "Procedimiento" in ln for ln in _flat(clean_pages(pages)))


def test_sentence_tail_repeated_at_the_top_of_pages_is_not_a_header() -> None:
    tail = "prestar sus servicios."  # the end of a sentence that started on the previous page
    pages = [
        [
            tail if i < 4 else f"Línea inicial distinta número {w}",
            f"El estudiante entregará el documento {w} al asesor. \n",
        ]
        for i, w in enumerate(_WORDS)
    ]
    assert _flat(clean_pages(pages)).count(tail) == 4


def test_reform_notes_without_dof_and_glued_to_other_text_are_removed() -> None:
    pages = [
        [
            "Numeral adicionado 19-09-2014 \n",
            "Determinar el criterio de evaluación a aplicar Numeral adicionado DOF 21-11-2012 Productos \n",
        ]
    ]
    assert _flat(clean_pages(pages)) == ["Determinar el criterio de evaluación a aplicar Productos"]


def test_two_line_chapter_heading_is_a_title_not_a_sentence() -> None:
    pages = [
        [
            "Capítulo VII \nDe las operaciones a crédito \n",
            "Artículo 62.- El proveedor deberá informar el costo total del crédito. \n",
        ]
    ]
    got = units_of(pages)
    assert [(u.text, u.section_ref, u.section_title) for u in got] == [
        (
            "El proveedor deberá informar el costo total del crédito.",
            "Art. 62",
            "Capítulo VII De las operaciones a crédito",
        )
    ]


def test_short_repeated_labels_are_kept() -> None:
    pages = [
        ["Requisitos: \n", f"El estudiante entregará el documento {w} al asesor. \n"]
        if i < 4  # < 50 % of pages
        else [f"El estudiante entregará el documento {w} al asesor. \n"]
        for i, w in enumerate(_WORDS)
    ]
    assert _flat(clean_pages(pages)).count("Requisitos:") == 4


# ------------------------------------------------------------------ section_title in chunks


def test_chunk_title_is_the_title_of_its_first_new_sentence() -> None:
    units = [Unit(f"S{i:03d} " + "x" * 175, 1, section_title="A" if i < 8 else "B") for i in range(30)]
    chunks = build_chunks(units)
    assert len(chunks) > 3
    assert chunks[0].section_title == "A"
    for i, c in enumerate(chunks):
        first_new = c.sentence_start + 1 if i > 0 and c.sentence_end > c.sentence_start else c.sentence_start
        assert c.section_title == units[first_new].section_title
    assert any(c.section_title == "B" for c in chunks)


# ------------------------------------------------------------------ pasted text == PDF text


def test_pasted_text_matches_page_based_text() -> None:
    body = "12.4.1.7 El alumno entregará el informe. Se aplicará el Art. 5 del reglamento.\n\nEl asesor deberá revisar:\na) la bitácora;\nb) el reporte."
    from_text = ingest_text(body)
    from_pages = units_of(
        [
            [
                "12.4.1.7 El alumno entregará el informe. Se aplicará el Art. 5 del reglamento.",
                "El asesor deberá revisar:\na) la bitácora;\nb) el reporte.",
            ]
        ]
    )
    assert from_text.units == from_pages
    assert from_text.page_count == 1 and {u.page for u in from_text.units} == {1}


def test_pasted_text_without_blank_lines_treats_each_line_as_block() -> None:
    result = ingest_text("El alumno debe inscribirse en tiempo.\nEl asesor firmará la carta de aceptación.")
    assert len(result.units) == 2


# ------------------------------------------------------------------ chunks


def _many_units(n: int, length: int = 180) -> list[Unit]:
    return [Unit(f"S{i:03d} " + "x" * (length - 5), page=1 + i // 10) for i in range(n)]


def test_chunks_have_target_size_and_one_sentence_overlap() -> None:
    units = _many_units(60)
    chunks = build_chunks(units)
    assert len(chunks) > 3
    for prev, nxt in zip(chunks, chunks[1:]):
        assert nxt.sentence_start == prev.sentence_end  # exactly one shared sentence
        assert nxt.sentence_end > prev.sentence_end  # always progresses
    assert all(800 <= len(c.text) <= 1200 for c in chunks[:-1])
    assert chunks[0].sentence_start == 0 and chunks[-1].sentence_end == len(units) - 1
    assert chunks[0].page_start == 1 and chunks[0].page_end >= chunks[0].page_start


def test_a_very_long_sentence_still_progresses() -> None:
    units = [Unit("a" * 1500, 1), Unit("b" * 100, 1), Unit("c" * 1500, 2), Unit("d" * 50, 2)]
    chunks = build_chunks(units)
    covered = {i for c in chunks for i in range(c.sentence_start, c.sentence_end + 1)}
    assert covered == {0, 1, 2, 3}
    assert chunks[-1].sentence_end == 3


def test_empty_input_gives_no_chunks() -> None:
    assert build_chunks([]) == []


# ------------------------------------------------------------------ persistence


def test_noise_is_flagged_not_deleted_and_titles_are_saved() -> None:
    engine = create_db_engine("sqlite://")
    init_db(engine)
    text = (
        "CAPITULO II\n\nArtículo 7.- El alumno deberá inscribirse en tiempo.\n\n"
        "RFC remitente Domicilio\n\nPeso bruto total del vehículo en kilogramos"
    )
    result = ingest_text(text)
    assert result.stats["sentences"] == 3 and result.stats["noise"] == 2
    with Session(engine) as session:
        save_ingested(session, result, document_id=str(uuid.uuid4()))
        session.commit()
        rows = session.scalars(select(Sentence).order_by(Sentence.ordinal)).all()
        assert [(r.is_noise, r.noise_reason, r.sent_to_llm) for r in rows] == [
            (False, None, True),
            (True, "too_short", False),
            (True, "no_verb_no_closing", False),
        ]
        assert rows[0].section_ref == "Art. 7" and rows[0].section_title == "CAPITULO II"
        assert session.scalars(select(Chunk)).one().section_title == "CAPITULO II"


def test_reingesting_a_corpus_document_keeps_its_origin() -> None:
    engine = create_db_engine("sqlite://")
    init_db(engine)
    result = ingest_text("El alumno entregará el informe.", title="demo")
    doc_id = str(uuid.uuid4())
    corpus = {"source_id": "demo", "domain": "academic", "split": "test_in"}
    with Session(engine) as session:
        save_ingested(session, result, document_id=doc_id, extra_stats=corpus)
        save_ingested(session, result, document_id=doc_id)  # e.g. the day 4 e2e run: no extra_stats
        session.commit()
        stats = session.get(Document, doc_id).stats
        assert {k: stats[k] for k in corpus} == corpus and stats["sentences"] == 1


def test_save_roundtrip_and_idempotent_replacement() -> None:
    engine = create_db_engine("sqlite://")
    init_db(engine)
    result = ingest_text("5.1.2 El alumno entregará el informe.\n\nSe requiere:\na) acta;\nb) CURP.", title="demo")
    doc_id = str(uuid.uuid4())
    with Session(engine) as session:
        save_ingested(session, result, document_id=doc_id, extra_stats={"domain": "academic"})
        save_ingested(session, result, document_id=doc_id, extra_stats={"domain": "academic"})  # replace
        session.commit()
        assert session.scalar(select(Document).where(Document.id == doc_id)).stats["domain"] == "academic"
        sentences = session.scalars(select(Sentence).order_by(Sentence.ordinal)).all()
        assert [s.text for s in sentences] == [
            "El alumno entregará el informe.",
            "Se requiere: acta;",
            "Se requiere: CURP.",
        ]
        assert sentences[0].section_ref == "5.1.2" and [s.is_list_unit for s in sentences] == [False, True, True]
        chunk = session.scalars(select(Chunk)).one()
        assert (chunk.sentence_start, chunk.sentence_end) == (0, 2)
        # Deleting the document cascades to sentences and chunks.
        session.delete(session.get(Document, doc_id))
        session.commit()
        assert session.scalars(select(Sentence)).all() == [] and session.scalars(select(Chunk)).all() == []
