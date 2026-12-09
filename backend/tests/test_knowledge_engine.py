"""Knowledge engine: evidence verification, type validation, node fusion and orphan cleanup. No network, no e5."""

import zlib

import numpy as np
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import create_db_engine, init_db
from app.models import Chunk, Document, Evidence, Node, Relation
from app.schemas.extraction import FragmentExtraction
from app.services.ai.knowledge.engine import (
    ChunkContext,
    NodeIndex,
    build_graph,
    lexically_compatible,
    relation_confidence,
    remove_orphans,
)
from app.services.ai.knowledge.evidence import quote_page, verify_quote
from app.services.ai.knowledge.ontology import ALLOWED, relation_allowed

TEXT = (
    "El alumno deberá inscribirse en el periodo ordinario. Para inscribirse, el alumno debe pagar la cuota de "
    "$1,200.00. La Coordinación registra la inscripción en el sistema."
)


def _unit(seed: int) -> np.ndarray:
    v = np.random.default_rng(seed).normal(size=384).astype(np.float32)
    return v / np.linalg.norm(v)


class FakeEmbedder:
    """Same vector for texts that share the key in `groups`; random (near-orthogonal) otherwise."""

    def __init__(self, groups: dict[str, int] | None = None) -> None:
        self.groups = groups or {}
        self.calls = 0

    def embed(self, texts):
        self.calls += 1
        out = []
        for t in texts:
            seed = next((g for key, g in self.groups.items() if key in t), zlib.crc32(t.encode()) % 10_000 + 1000)
            out.append(_unit(seed))
        return np.stack(out)


@pytest.fixture
def session():
    engine = create_db_engine("sqlite://")
    init_db(engine)
    with Session(engine) as s:
        s.add(Document(id="d1", title="Doc", source_type="text"))
        for cid in ("c1", "c2"):
            s.add(
                Chunk(
                    id=cid, document_id="d1", ordinal=int(cid[1]), text=TEXT, sentence_start=0, sentence_end=2,
                    page_start=3, page_end=4,
                )
            )  # fmt: skip
        s.flush()
        yield s


def _ctx(cid: str = "c1") -> ChunkContext:
    sentences = [
        ("El alumno deberá inscribirse en el periodo ordinario.", 3),
        ("Para inscribirse, el alumno debe pagar la cuota de $1,200.00.", 4),
        ("La Coordinación registra la inscripción en el sistema.", 4),
    ]
    return ChunkContext(id=cid, document_id="d1", text=TEXT, page_start=3, sentences=sentences)


def _extraction(elements, relations=()) -> FragmentExtraction:
    return FragmentExtraction.model_validate({"fragment": 1, "elements": list(elements), "relations": list(relations)})


RULE = {"id": "E1", "type": "RULE", "name": "Inscripción en periodo ordinario",
        "quote": "El alumno deberá inscribirse en el periodo ordinario"}  # fmt: skip
COND = {"id": "E2", "type": "CONDITION", "name": "Pago de cuota", "quote": "el alumno debe pagar la cuota de $1,200.00",
        "attributes": [{"key": "monto", "value": "$1,200.00"}]}  # fmt: skip
PROC = {"id": "E3", "type": "PROCESS", "name": "Registro de la inscripción",
        "quote": "La Coordinación registra la inscripción en el sistema"}  # fmt: skip
ALUMNO = {"id": "E4", "type": "ENTITY", "name": "Alumno", "quote": "el alumno"}


# ------------------------------------------------------------------ evidence and ontology


def test_quotes_are_verified_after_normalization_and_with_a_fuzzy_margin() -> None:
    assert verify_quote("EL ALUMNO  deberá inscribirse", TEXT)
    assert verify_quote("el alumno debera inscribirse en el periodo ordinaro", TEXT)  # accents and a typo
    assert not verify_quote("El alumno podrá darse de baja en cualquier momento", TEXT)  # invented
    assert not verify_quote("el", TEXT) and not verify_quote("", TEXT)


def test_quotes_that_flip_the_meaning_or_exceed_the_chunk_are_not_verified() -> None:
    chunk = "El arrendatario no podrá subarrendar el inmueble sin autorización escrita del arrendador."
    assert verify_quote("no podrá subarrendar el inmueble", chunk)
    assert not verify_quote("el arrendatario podrá subarrendar el inmueble", chunk)  # the "no" is gone
    assert not verify_quote(
        "El arrendatario no podrá subarrendar el inmueble " + "y además pagará una multa extra de mil pesos", chunk
    )
    assert not verify_quote(chunk + " Además puede ceder el contrato libremente.", chunk)  # longer than the chunk
    assert not verify_quote("plazo", "El plazo es de cuatro meses.")  # too short to mean anything
    assert verify_quote("sin autorización escrita", chunk)
    assert not verify_quote("con autorización escrita del arrendador", chunk)  # "sin" turned into "con"


def test_the_page_comes_from_the_sentence_that_holds_the_quote() -> None:
    assert quote_page("registra la inscripción", _ctx().sentences, default=3) == 4
    assert quote_page("periodo ordinario", _ctx().sentences, default=9) == 3


def test_relation_table_matches_decisions() -> None:
    assert relation_allowed("EXCEPTION_TO", "EXCEPTION", "RULE")
    assert not relation_allowed("EXCEPTION_TO", "RULE", "EXCEPTION")
    assert relation_allowed("PART_OF", "ENTITY", "ENTITY") and not relation_allowed("PART_OF", "PROCESS", "ENTITY")
    assert not relation_allowed("UNKNOWN", "RULE", "RULE")
    assert set(ALLOWED) == {"REQUIRES", "CONSTRAINS", "TRIGGERS", "EXCEPTION_TO", "INVOLVES", "PART_OF", "PRECEDES"}


# ------------------------------------------------------------------ build_graph


def test_nodes_relations_and_evidences_are_created_as_proposed(session) -> None:
    rels = [
        {"source": "E3", "target": "E2", "type": "REQUIRES", "confidence": 1.7, "quote": "debe pagar la cuota"},
        {"source": "E1", "target": "E4", "type": "INVOLVES", "confidence": 0.1, "quote": "El alumno deberá"},
    ]  # a confidence in the model's answer is ignored
    result = build_graph(
        session, [_ctx()], {"c1": _extraction([RULE, COND, PROC, ALUMNO], rels)}, FakeEmbedder(), NodeIndex()
    )
    assert result.stats["nodes_created"] == 4 and result.stats["relations_created_chunk"] == 2
    assert len(result.new_nodes) == 4 and len(result.node_ids) == 4
    cond = session.scalars(select(Node).where(Node.type == "CONDITION")).one()
    assert cond.attributes == {"monto": "$1,200.00"} and cond.normalized_name == "pago de cuota"
    relations = session.scalars(select(Relation)).all()
    assert {r.status for r in relations} == {"PROPOSED"} and {r.origin for r in relations} == {"chunk"}
    assert {r.confidence for r in relations} == {0.7}  # one literal evidence: 1.0 * 0.7, whatever the model said
    ev = session.scalars(select(Evidence).where(Evidence.node_id == cond.id)).one()
    assert (ev.document_id, ev.chunk_id, ev.page) == ("d1", "c1", 4)


def test_bad_quotes_unknown_elements_self_loops_and_bad_types_are_dropped_and_counted(session) -> None:
    fake = {"id": "E9", "type": "RULE", "name": "Baja voluntaria", "quote": "podrá darse de baja en cualquier momento"}
    rels = [
        {"source": "E1", "target": "E4", "type": "INVOLVES", "quote": "el alumno nunca dijo esto aquí"},
        {"source": "E1", "target": "E9", "type": "REQUIRES", "quote": "El alumno deberá"},
        {"source": "E4", "target": "E1", "type": "INVOLVES", "quote": "El alumno deberá"},  # ENTITY -> RULE
        {"source": "E1", "target": "E1", "type": "PART_OF", "quote": "El alumno deberá"},
    ]
    result = build_graph(
        session, [_ctx()], {"c1": _extraction([RULE, ALUMNO, fake], rels)}, FakeEmbedder(), NodeIndex()
    )
    s = result.stats
    assert s["elements_dropped_bad_quote"] == 1 and s["nodes_created"] == 2
    assert s["relations_dropped_bad_quote"] == 1
    assert s["relations_dropped_unknown_element"] == 1
    assert s["relations_dropped_bad_type"] == 1
    assert s["relations_dropped_self"] == 1
    assert session.scalars(select(Relation)).all() == []


def test_same_normalized_name_fuses_and_keeps_every_evidence_and_new_attributes(session) -> None:
    other_cond = {**COND, "name": "PAGO DE CUOTA", "quote": "debe pagar la cuota", "attributes": [{"key": "monto", "value": "otro"},
                  {"key": "plazo", "value": "5 días"}]}  # fmt: skip
    build_graph(
        session, [_ctx("c1"), _ctx("c2")], {"c1": _extraction([COND]), "c2": _extraction([other_cond])},
        FakeEmbedder(), NodeIndex(),
    )  # fmt: skip
    node = session.scalars(select(Node)).one()
    assert node.attributes == {"monto": "$1,200.00", "plazo": "5 días"}  # the first value of a key is kept
    assert len(node.evidences) == 2 and node.aliases == []  # same normalized name is not an alias


def test_similar_vectors_of_the_same_type_fuse_and_record_the_alias(session) -> None:
    embedder = FakeEmbedder({"Inscripción en periodo": 1, "Inscripción ordinaria": 1})
    alias = {**RULE, "id": "E5", "name": "Inscripción ordinaria"}
    result = build_graph(session, [_ctx()], {"c1": _extraction([RULE, alias])}, embedder, NodeIndex())
    node = session.scalars(select(Node)).one()
    assert node.aliases == ["Inscripción ordinaria"] and result.stats["nodes_merged"] == 1


def test_similar_vectors_with_unrelated_names_do_not_fuse(session) -> None:
    embedder = FakeEmbedder({"Alumno": 1, "Coordinación": 1})  # e5 puts different roles close together
    coordinacion = {"id": "E5", "type": "ENTITY", "name": "Coordinación", "quote": "La Coordinación"}
    result = build_graph(session, [_ctx()], {"c1": _extraction([ALUMNO, coordinacion])}, embedder, NodeIndex())
    assert len(session.scalars(select(Node)).all()) == 2 and result.stats["nodes_merged"] == 0


@pytest.mark.parametrize(
    ("a", "b"),
    [
        ("Extracción de nodos y relaciones en JSON por Gemini", "Extracción de nodos y relaciones por Gemini"),
        ("Gemini", "API de Gemini"),
        ("Inscripción en periodo ordinario", "Inscripción ordinaria"),  # gender: ordinario / ordinaria
        ("Requisitos para realizar la Residencia Profesional", "Realización de la Residencia Profesional"),
        ("Truncamiento de fragmentos largos", "Truncamiento de fragmentos al calcular embedding"),  # 2 of 3 words
    ],
)
def test_names_that_share_most_of_their_words_are_lexically_compatible(a: str, b: str) -> None:
    assert lexically_compatible(a, b) and lexically_compatible(b, a)


@pytest.mark.parametrize(
    ("a", "b"),
    [
        ("Director General del TecNM", "Director del Instituto"),
        ("Jefe de Departamento Académico", "Asesor interno"),
        ("Subdirección Académica", "Departamento Académico"),
        ("Solicitante", "Analista"),
        ("Comité de Ética", "Comité Académico del Instituto"),
        ("", "Analista"),  # no content words
        ("de la", "de la"),
    ],
)
def test_names_of_different_roles_are_not_lexically_compatible(a: str, b: str) -> None:
    assert not lexically_compatible(a, b)


def test_similar_vectors_of_different_types_do_not_fuse(session) -> None:
    embedder = FakeEmbedder({"Pago de cuota": 1, "Registro de la inscripción": 1})
    build_graph(session, [_ctx()], {"c1": _extraction([COND, PROC])}, embedder, NodeIndex())
    assert len(session.scalars(select(Node)).all()) == 2


def test_a_repeated_relation_gets_one_more_evidence_instead_of_a_copy(session) -> None:
    rel = {"source": "E1", "target": "E4", "type": "INVOLVES", "quote": "El alumno deberá"}
    stronger = {**rel, "quote": "El alumno deberá inscribirse"}
    build_graph(
        session, [_ctx("c1"), _ctx("c2")],
        {"c1": _extraction([RULE, ALUMNO], [rel]), "c2": _extraction([RULE, ALUMNO], [stronger])},
        FakeEmbedder(), NodeIndex(),
    )  # fmt: skip
    relation = session.scalars(select(Relation)).one()
    assert len(relation.evidences) == 2 and relation.confidence == 0.85  # a second evidence raises 0.70 to 0.85


def test_confidence_grows_with_evidences_and_drops_when_the_quote_barely_matches(session) -> None:
    rel = {"source": "E1", "target": "E4", "type": "INVOLVES", "quote": "El alumno deberá"}
    build_graph(session, [_ctx()], {"c1": _extraction([RULE, ALUMNO], [rel])}, FakeEmbedder(), NodeIndex())
    relation = session.scalars(select(Relation)).one()
    assert relation_confidence(session, relation.id) == 0.7
    # an evidence whose quote only approximately appears in its chunk (0.9 <= similarity < 1)
    session.add(Evidence(id="ev-fuzzy", relation_id=relation.id, document_id="d1", chunk_id="c2",
                         quote="el alumno debera inscribirse en el periodo ordinaro", page=3))  # fmt: skip
    session.flush()
    assert 0.6 < relation_confidence(session, relation.id) < 0.85  # below a second literal evidence (0.85)
    assert relation_confidence(session, "no-such-relation") == 0.0


def test_the_same_quote_twice_in_a_document_is_one_evidence(session) -> None:
    rel = {"source": "E1", "target": "E4", "type": "INVOLVES", "quote": "El alumno deberá"}
    again = {**RULE, "id": "E5"}  # the model repeated the element, and the relation with the same quote
    build_graph(
        session, [_ctx("c1"), _ctx("c2")],  # c2 repeats the text, like the sentence two chunks share
        {"c1": _extraction([RULE, ALUMNO, again], [rel, {**rel, "source": "E5"}]),
         "c2": _extraction([RULE, ALUMNO], [rel])},
        FakeEmbedder(), NodeIndex(),
    )  # fmt: skip
    node = session.scalars(select(Node).where(Node.type == "RULE")).one()
    relation = session.scalars(select(Relation)).one()
    assert len(node.evidences) == 1 and len(relation.evidences) == 1


def test_orphans_left_after_deleting_evidences_are_removed(session) -> None:
    rel = {"source": "E1", "target": "E4", "type": "INVOLVES", "quote": "El alumno deberá"}
    index = NodeIndex()
    build_graph(session, [_ctx()], {"c1": _extraction([RULE, ALUMNO], [rel])}, FakeEmbedder(), index)
    session.query(Evidence).delete()
    removed = remove_orphans(session)
    assert len(removed) == 2
    assert session.scalars(select(Node)).all() == [] and session.scalars(select(Relation)).all() == []
    index.remove(removed)
    assert index.ids == [] and index.vectors.shape == (0, 384)


def test_node_index_grows_removes_and_searches_within_a_type() -> None:
    import numpy as np

    from app.services.ai.knowledge.engine import NodeIndex

    index = NodeIndex(dim=4)
    unit = np.eye(4, dtype=np.float32)
    for i in range(40):  # past the first buffer, twice
        index.add(f"r{i}", "RULE", unit[i % 4])
    index.add("e0", "ENTITY", unit[0])
    assert index.vectors.shape == (41, 4)
    assert index.candidates("ENTITY", unit[0], 0.5, 5) == ["e0"]
    assert set(index.candidates("RULE", unit[1], 0.9, 100)) == {f"r{i}" for i in range(1, 40, 4)}
    assert index.candidates("PROCESS", unit[0], 0.0, 5) == []
    index.remove({"e0", "r1"})
    assert index.vectors.shape == (39, 4) and "r1" not in index.candidates("RULE", unit[1], 0.9, 100)
    index.add("late", "ENTITY", unit[2])
    assert index.candidates("ENTITY", unit[2], 0.9, 5) == ["late"]
