"""Knowledge tables (nodes, relations, evidences) and jobs: defaults, the one-owner rule and cascades."""

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import create_db_engine, init_db
from app.models import Chunk, Document, Evidence, Job, Node, Relation


@pytest.fixture
def session():
    engine = create_db_engine("sqlite://")
    init_db(engine)
    with Session(engine) as s:
        s.add(Document(id="d1", title="Doc", source_type="text"))
        s.add(
            Chunk(
                id="c1",
                document_id="d1",
                ordinal=0,
                text="El alumno deberá inscribirse.",
                sentence_start=0,
                sentence_end=0,
                page_start=1,
                page_end=1,
            )
        )
        s.flush()
        yield s


def _graph(s: Session) -> Relation:
    a = Node(id="n1", type="RULE", name="Inscripción", normalized_name="inscripcion")
    b = Node(id="n2", type="ENTITY", name="Alumno", normalized_name="alumno")
    r = Relation(id="r1", type="INVOLVES", source_id="n1", target_id="n2", confidence=0.9)
    s.add_all([a, b, r])
    s.flush()
    s.add_all(
        [
            Evidence(id="e1", node_id="n1", document_id="d1", chunk_id="c1", page=1, quote="deberá inscribirse"),
            Evidence(id="e2", relation_id="r1", document_id="d1", chunk_id="c1", page=1, quote="El alumno deberá"),
        ]
    )
    s.flush()
    return r


def test_relation_defaults_to_proposed_from_a_chunk(session) -> None:
    r = _graph(session)
    assert (r.status, r.origin) == ("PROPOSED", "chunk")
    assert r.source.name == "Inscripción" and r.target.type == "ENTITY"
    assert [e.quote for e in r.evidences] == ["El alumno deberá"]
    assert session.get(Node, "n1").attributes == {} and session.get(Node, "n1").aliases == []


@pytest.mark.parametrize("owners", [{}, {"node_id": "n1", "relation_id": "r1"}])
def test_an_evidence_belongs_to_exactly_one_owner(session, owners) -> None:
    _graph(session)
    session.add(Evidence(id="bad", document_id="d1", chunk_id="c1", page=1, quote="x", **owners))
    with pytest.raises(IntegrityError):
        session.flush()


def test_deleting_a_document_removes_its_evidences_and_jobs(session) -> None:
    _graph(session)
    session.add(Job(id="j1", document_id="d1"))
    session.flush()
    assert session.get(Job, "j1").status == "pending" and session.get(Job, "j1").progress == 0
    session.delete(session.get(Document, "d1"))
    session.flush()
    session.expire_all()
    assert session.scalars(select(Evidence)).all() == []
    assert session.scalars(select(Job)).all() == []
    assert len(session.scalars(select(Node)).all()) == 2  # orphan nodes are cleaned by the engine, not by SQL


def test_deleting_a_node_removes_its_relations(session) -> None:
    _graph(session)
    session.delete(session.get(Node, "n2"))
    session.flush()
    session.expire_all()
    assert session.scalars(select(Relation)).all() == []
