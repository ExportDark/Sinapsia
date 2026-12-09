"""Second pass between chunks: pair selection, the LLM decides, both quotes verified. Fake provider and vectors."""

import re

import numpy as np
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import create_db_engine, init_db
from app.models import Chunk, Document, Relation
from app.schemas.extraction import FragmentExtraction, RelationType
from app.schemas.relating import RelatePairsResponse
from app.services.ai.knowledge.engine import ChunkContext, NodeIndex, build_graph
from app.services.ai.knowledge.second_pass import run_second_pass, select_pairs
from app.services.ai.llm.base import LLMProvider
from app.services.ai.llm.relating import GUIDE, NodeSide, PairInput, build_prompt

T1 = "La empresa cobrará una comisión mensual por manejo de cuenta. El área de cobranza aplica el cargo."
T2 = "Los clientes con nómina no pagarán la comisión por manejo de cuenta. El cliente presenta su comprobante."


def _unit(*weights: float) -> np.ndarray:
    v = np.zeros(384, dtype=np.float32)
    v[: len(weights)] = weights
    return v / np.linalg.norm(v)


class Embedder:
    VECTORS = {
        "Cobro de comisión": _unit(1, 0.1),
        "Exención por nómina": _unit(1, 0.3),  # cosine ~0.98 with the rule
        "Área de cobranza": _unit(0, 1),
        "Cliente": _unit(0, 1, 0.6),  # cosine ~0.86 with the area: a pair, not a fusion (< 0.92)
    }

    def embed(self, texts):
        return np.stack([next(v for k, v in self.VECTORS.items() if t.startswith(k)) for t in texts])


class FakeProvider(LLMProvider):
    def __init__(self, decide) -> None:
        super().__init__()
        self.decide = decide
        self.prompts: list[str] = []

    def generate(self, prompt, response_model):
        assert response_model is RelatePairsResponse
        self.prompts.append(prompt)
        numbers = [int(n) for n in re.findall(r"### PAR (\d+)", prompt)]
        return response_model.model_validate({"pairs": [self.decide(n, prompt) for n in numbers]})


def _fresh():
    """A new in-memory database with the two chunks and their graph (new random node ids every time)."""
    engine = create_db_engine("sqlite://")
    init_db(engine)
    s = Session(engine)
    s.add(Document(id="d1", title="Doc", source_type="text"))
    for i, text in enumerate([T1, T2], start=1):
        s.add(Chunk(id=f"c{i}", document_id="d1", ordinal=i, text=text, sentence_start=0, sentence_end=1,
                    page_start=i, page_end=i))  # fmt: skip
    s.flush()
    chunks = [
        ChunkContext("c1", "d1", T1, 1, [(t + ".", 1) for t in T1.rstrip(".").split(". ")]),
        ChunkContext("c2", "d1", T2, 2, [(t + ".", 2) for t in T2.rstrip(".").split(". ")]),
    ]
    extractions = {
        "c1": FragmentExtraction.model_validate({"fragment": 1, "elements": [
            {"id": "E1", "type": "RULE", "name": "Cobro de comisión", "quote": "cobrará una comisión mensual"},
            {"id": "E2", "type": "ENTITY", "name": "Área de cobranza", "quote": "El área de cobranza"}]}),
        "c2": FragmentExtraction.model_validate({"fragment": 1, "elements": [
            {"id": "E1", "type": "EXCEPTION", "name": "Exención por nómina", "quote": "no pagarán la comisión"},
            {"id": "E2", "type": "ENTITY", "name": "Cliente", "quote": "El cliente presenta"}]}),
    }  # fmt: skip
    result = build_graph(s, chunks, extractions, Embedder(), NodeIndex())
    return s, chunks, result


@pytest.fixture
def setup():
    s, chunks, result = _fresh()
    yield s, chunks, result
    s.close()


def _ids(s: Session) -> dict[str, str]:
    from app.models import Node

    return {n.name: n.id for n in s.scalars(select(Node))}


def test_pairs_come_from_different_chunks_with_an_allowed_type_and_high_cosine(setup) -> None:
    s, _, result = setup
    ids = _ids(s)
    pairs = select_pairs(s, result)
    names = {frozenset((a, b)) for a, b, _ in pairs}
    assert frozenset((ids["Cobro de comisión"], ids["Exención por nómina"])) in names
    assert frozenset((ids["Área de cobranza"], ids["Cliente"])) in names  # PART_OF is allowed ENTITY-ENTITY
    assert all(score >= 0.8 for *_, score in pairs)
    assert select_pairs(s, result, threshold=0.999) == []
    assert len(select_pairs(s, result, max_pairs=1)) == 1


def test_pairs_do_not_depend_on_the_random_node_ids() -> None:
    def named_pairs():
        s, _, result = _fresh()
        names = {v: k for k, v in _ids(s).items()}
        return [(names[a], names[b], round(score, 6)) for a, b, score in select_pairs(s, result)]

    assert named_pairs() == named_pairs()  # same order and orientation: the same prompt, served by the cache


def test_the_model_decides_and_the_relation_keeps_one_evidence_per_side(setup) -> None:
    s, chunks, result = setup

    def decide(n, prompt):
        block = prompt.split(f"### PAR {n}")[1].split("### PAR")[0]
        if "Exención" not in block:
            return {"pair": n, "related": False}
        exception_is_a = block.index("Exención") < block.index("Cobro")
        return {"pair": n, "related": True, "type": "EXCEPTION_TO",
                "direction": "A_TO_B" if exception_is_a else "B_TO_A", "confidence": 0.8,
                "quote_a": "no pagarán la comisión" if exception_is_a else "cobrará una comisión mensual",
                "quote_b": "cobrará una comisión mensual" if exception_is_a else "no pagarán la comisión"}  # fmt: skip

    provider = FakeProvider(decide)
    stats = run_second_pass(s, provider, result, chunks, "d1")
    assert stats["pairs_proposed"] == 2 and stats["requests"] == 1 and stats["relations_created_cross_chunk"] == 1
    relation = s.scalars(select(Relation)).one()
    ids = _ids(s)
    assert (relation.source_id, relation.target_id) == (ids["Exención por nómina"], ids["Cobro de comisión"])
    assert (relation.origin, relation.status) == ("cross_chunk", "PROPOSED")
    assert sorted(e.chunk_id for e in relation.evidences) == ["c1", "c2"]
    remaining = {frozenset((a, b)) for a, b, _ in select_pairs(s, result)}
    assert frozenset((ids["Exención por nómina"], ids["Cobro de comisión"])) not in remaining  # related: not again
    assert len(remaining) == 1


def test_bad_quotes_or_types_from_the_model_create_nothing(setup) -> None:
    s, chunks, result = setup
    answers = iter(
        [
            {"related": True, "type": "EXCEPTION_TO", "quote_a": "texto inventado por el modelo", "quote_b": "x"},
            {"related": True, "type": "PRECEDES", "quote_a": "El área de cobranza", "quote_b": "El cliente"},
        ]
    )
    stats = run_second_pass(s, FakeProvider(lambda n, _: {"pair": n, **next(answers)}), result, chunks, "d1")
    assert stats["relations_dropped_bad_quote"] + stats["relations_dropped_bad_type"] == 2
    assert s.scalars(select(Relation)).all() == []


def test_prompt_shows_both_sides_with_their_context_and_no_reserved_domain() -> None:
    a = NodeSide("n1", "RULE", "Cobro", "Se cobra.", "La empresa cobrará una comisión.")
    b = NodeSide("n2", "EXCEPTION", "Exención", "", "Los clientes con nómina no pagarán.")
    prompt = build_prompt([(1, PairInput(a, b))])
    assert '### PAR 1\nA = RULE "Cobro" — Se cobra.' in prompt and 'contexto B: "Los clientes' in prompt
    assert "n1" not in prompt.split("PARES")[1]
    for name in RelationType.__members__:
        assert name in GUIDE
    for banned in ("transport", "paquete", "carga", "fiscal", "impuesto", "logíst"):
        assert banned not in GUIDE.lower()


T3 = "El residente debe tener el seguro vigente. El residente inicia la residencia."


class CondEmbedder:
    VECTORS = {
        "Seguro vigente": _unit(1, 0.2),
        "Inicio de residencia": _unit(1, 0.4),
        "Residente": _unit(0, 1),
    }

    def embed(self, texts):
        return np.stack([next(v for k, v in self.VECTORS.items() if t.startswith(k)) for t in texts])


def _condition_setup():
    engine = create_db_engine("sqlite://")
    init_db(engine)
    s = Session(engine)
    s.add(Document(id="d1", title="Doc", source_type="text"))
    s.add(
        Chunk(id="c1", document_id="d1", ordinal=1, text=T3, sentence_start=0, sentence_end=1, page_start=1, page_end=1)
    )
    s.flush()
    chunk = ChunkContext("c1", "d1", T3, 1, [(t + ".", 1) for t in T3.rstrip(".").split(". ")])
    extraction = FragmentExtraction.model_validate({"fragment": 1, "elements": [
        {"id": "E1", "type": "CONDITION", "name": "Seguro vigente", "quote": "tener el seguro vigente"},
        {"id": "E2", "type": "PROCESS", "name": "Inicio de residencia", "quote": "inicia la residencia"},
        {"id": "E3", "type": "ENTITY", "name": "Residente", "quote": "El residente inicia"}]})  # fmt: skip
    result = build_graph(s, [chunk], {"c1": extraction}, CondEmbedder(), NodeIndex())
    return s, chunk, result


def test_an_isolated_condition_is_paired_with_the_process_of_its_chunk_and_related_with_both_quotes() -> None:
    from app.models import Node
    from app.services.ai.knowledge.second_pass import run_condition_pass, select_condition_pairs

    s, chunk, result = _condition_setup()
    ids = {n.name: n.id for n in s.scalars(select(Node))}
    pairs = select_condition_pairs(s, result)
    assert [(a, b, c) for a, b, c in pairs] == [(ids["Seguro vigente"], ids["Inicio de residencia"], "c1")]  # no ENTITY

    def decide(n, prompt):
        assert "MISMA parte" in prompt
        return {"pair": n, "related": True, "type": "REQUIRES",
                "direction": "B_TO_A", "quote_a": "tener el seguro vigente", "quote_b": "inicia la residencia"}  # fmt: skip

    stats = run_condition_pass(s, FakeProvider(decide), result, [chunk], "d1")
    relation = s.scalars(select(Relation)).one()
    assert stats["relations_created_chunk"] == 1 and relation.origin == "chunk"
    assert (relation.type, relation.source_id, relation.target_id) == (
        "REQUIRES", ids["Inicio de residencia"], ids["Seguro vigente"]
    )  # fmt: skip
    assert len(relation.evidences) == 2 and relation.status == "PROPOSED"
    assert select_condition_pairs(s, result) == []  # no longer isolated: nothing more to ask


def test_the_condition_pass_drops_invented_quotes_and_wrong_types() -> None:
    from app.services.ai.knowledge.second_pass import run_condition_pass

    s, chunk, result = _condition_setup()
    bad = {"related": True, "type": "REQUIRES", "direction": "A_TO_B", "quote_a": "inventado", "quote_b": "x"}
    stats = run_condition_pass(s, FakeProvider(lambda n, _: {"pair": n, **bad}), result, [chunk], "d1")
    assert stats["relations_dropped_bad_quote"] == 1 and s.scalars(select(Relation)).all() == []
    wrong = {"related": True, "type": "EXCEPTION_TO", "direction": "A_TO_B",
             "quote_a": "tener el seguro vigente", "quote_b": "inicia la residencia"}  # fmt: skip
    stats = run_condition_pass(s, FakeProvider(lambda n, _: {"pair": n, **wrong}), result, [chunk], "d1")
    assert (
        stats["relations_dropped_bad_type"] == 1 and s.scalars(select(Relation)).all() == []
    )  # EXCEPTION_TO fits neither way


def test_the_condition_pass_fixes_a_reversed_direction_when_the_ontology_allows_one_way_only() -> None:
    from app.services.ai.knowledge.second_pass import run_condition_pass

    s, chunk, result = _condition_setup()
    reversed_ = {"related": True, "type": "REQUIRES", "direction": "A_TO_B",
                 "quote_a": "tener el seguro vigente", "quote_b": "inicia la residencia"}  # fmt: skip
    stats = run_condition_pass(s, FakeProvider(lambda n, _: {"pair": n, **reversed_}), result, [chunk], "d1")
    relation = s.scalars(select(Relation)).one()
    assert stats["relations_direction_fixed"] == 1
    assert (relation.type, relation.source.type, relation.target.type) == ("REQUIRES", "PROCESS", "CONDITION")


T4 = "El residente entrega el informe. Después el asesor revisa el informe."


class StructureEmbedder:
    VECTORS = {
        "Entrega del informe": _unit(1, 0.1),
        "Revisión del informe": _unit(1, 0.3),
        "Residente": _unit(0, 1),
    }

    def embed(self, texts):
        return np.stack([next(v for k, v in self.VECTORS.items() if t.startswith(k)) for t in texts])


def _structure_setup():
    engine = create_db_engine("sqlite://")
    init_db(engine)
    s = Session(engine)
    s.add(Document(id="d1", title="Doc", source_type="text"))
    s.add(
        Chunk(id="c1", document_id="d1", ordinal=1, text=T4, sentence_start=0, sentence_end=1, page_start=1, page_end=1)
    )
    s.flush()
    chunk = ChunkContext("c1", "d1", T4, 1, [(t + ".", 1) for t in T4.rstrip(".").split(". ")])
    extraction = FragmentExtraction.model_validate({"fragment": 1, "elements": [
        {"id": "E1", "type": "PROCESS", "name": "Entrega del informe", "quote": "entrega el informe"},
        {"id": "E2", "type": "PROCESS", "name": "Revisión del informe", "quote": "asesor revisa el informe"},
        {"id": "E3", "type": "ENTITY", "name": "Residente", "quote": "El residente entrega"}]})  # fmt: skip
    return s, chunk, build_graph(s, [chunk], {"c1": extraction}, StructureEmbedder(), NodeIndex())


def test_the_structure_pass_pairs_the_steps_of_a_chunk_and_never_an_entity() -> None:
    from app.models import Node
    from app.services.ai.knowledge.second_pass import run_structure_pass, select_structure_pairs

    s, chunk, result = _structure_setup()
    ids = {n.name: n.id for n in s.scalars(select(Node))}
    pairs = select_structure_pairs(s, result)
    assert [frozenset((a, b)) for a, b, _ in pairs] == [
        frozenset((ids["Entrega del informe"], ids["Revisión del informe"]))
    ]  # the ENTITY is left out: only INVOLVES fits there

    def decide(n, prompt):
        assert "MISMA parte" in prompt and "PRECEDES" in prompt
        first_is_a = prompt.index("Entrega") < prompt.index("Revisión")
        return {"pair": n, "related": True, "type": "PRECEDES", "direction": "A_TO_B" if first_is_a else "B_TO_A",
                "quote_a": "entrega el informe" if first_is_a else "asesor revisa el informe",
                "quote_b": "asesor revisa el informe" if first_is_a else "entrega el informe"}  # fmt: skip

    stats = run_structure_pass(s, FakeProvider(decide), result, [chunk], "d1")
    relation = s.scalars(select(Relation)).one()
    assert stats["relations_created_chunk"] == 1 and relation.type == "PRECEDES"
    assert (relation.source_id, relation.target_id) == (ids["Entrega del informe"], ids["Revisión del informe"])
    assert select_structure_pairs(s, result) == []  # related now: not asked again
