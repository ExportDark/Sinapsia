"""POST /documents, POST /documents/text and GET /jobs/{id} running the whole pipeline with fakes: no e5, no
Chroma files, no network. Background tasks run inside the TestClient call."""

import re
import zlib

import numpy as np
import pymupdf
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from app.api.documents import MAX_PDF_BYTES, get_pipeline
from app.core.config import Settings, get_settings
from app.core.database import create_db_engine, get_session_factory, init_db
from app.main import app
from app.models import Document, Evidence, Job, Node, Relation, Sentence
from app.schemas.extraction import ExtractionResponse
from app.schemas.relating import RelatePairsResponse
from app.services.ai.knowledge.engine import NodeIndex
from app.services.ai.llm.base import LLMError, LLMProvider
from app.services.ai.neural_network.data import CLASSES
from app.services.pipeline import Source, run_job

TEXT = """Lineamientos del programa de becas

El solicitante deberá entregar la solicitud firmada dentro de los primeros diez días hábiles del semestre.

El comité revisa las solicitudes y publica los resultados en el portal institucional.

Para conservar la beca, el alumno debe mantener un promedio mínimo de 8.5 en cada periodo escolar.
"""


class FakeEmbedder:
    def embed(self, texts):
        out = []
        for t in texts:
            v = np.random.default_rng(zlib.crc32(t.encode())).normal(size=384).astype(np.float32)
            out.append(v / np.linalg.norm(v))
        return np.stack(out) if out else np.zeros((0, 384), dtype=np.float32)


class FakeClassifier:
    threshold = 0.8

    def predict_proba(self, texts):
        probs = np.full((len(texts), 5), 0.02)
        for i, t in enumerate(texts):
            label = (
                "RULE" if "deberá" in t else "CONDITION" if "Para " in t else "PROCESS" if "revisa" in t else "OTHER"
            )
            probs[i, CLASSES.index(label)] = 0.92
        return probs


class FakeStore:
    def __init__(self) -> None:
        self.chunks: dict[str, dict] = {}
        self.nodes: dict[str, tuple] = {}

    def replace_document_chunks(self, document_id, ids, texts, vectors, metas):
        self.chunks = {k: v for k, v in self.chunks.items() if v["document_id"] != document_id}
        self.chunks.update({i: m for i, m in zip(ids, metas)})

    def add_nodes(self, nodes):
        self.nodes.update({n[0]: n for n in nodes})

    def delete_nodes(self, ids):
        for i in ids:
            self.nodes.pop(i, None)

    def load_node_index(self):
        index = NodeIndex()
        for node_id, node_type, _, vector in self.nodes.values():
            index.add(node_id, node_type, vector)
        return index


class FakeProvider(LLMProvider):
    """One element per non-OTHER sentence, quoting it; plus the 'comité' entity and a relation to it."""

    def generate(self, prompt, response_model):
        self.stats.requests += 1
        if response_model is RelatePairsResponse:
            numbers = re.findall(r"### PAR (\d+)", prompt)
            return response_model.model_validate({"pairs": [{"pair": int(n), "related": False} for n in numbers]})
        assert response_model is ExtractionResponse
        fragments = []
        for number, body in re.findall(r"### FRAGMENTO (\d+)[^\n]*\n(.*?)(?=\n### FRAGMENTO|\Z)", prompt, re.S):
            elements, relations = [], []
            for label, text in re.findall(r"^\[(\w+)\] \d+\. (.+)$", body, re.M):
                if label == "OTHER":
                    continue
                eid = f"E{len(elements) + 1}"
                elements.append({"id": eid, "type": label, "name": text[:40], "quote": text[:60]})
                if "comité" in text:
                    elements.append({"id": "C", "type": "ENTITY", "name": "Comité", "quote": "El comité"})
                    relations.append({"source": eid, "target": "C", "type": "INVOLVES", "quote": "El comité revisa"})
            fragments.append({"fragment": int(number), "elements": elements, "relations": relations})
        return response_model.model_validate({"fragments": fragments})


class FakePipeline:
    def __init__(self, provider: LLMProvider | None = None) -> None:
        self.embedder, self.classifier, self.store = FakeEmbedder(), FakeClassifier(), FakeStore()
        self._provider = provider or FakeProvider()

    def provider(self):
        return self._provider


class BrokenProvider(LLMProvider):
    def generate(self, prompt, response_model):
        raise LLMError("GEMINI_API_KEY está vacía: configúrala en backend/.env")


@pytest.fixture
def env(tmp_path):
    engine = create_db_engine(f"sqlite:///{tmp_path / 'test.db'}")
    init_db(engine)
    factory = sessionmaker(engine, expire_on_commit=False)
    pipeline = FakePipeline()
    settings = Settings(_env_file=None, uploads_dir=tmp_path / "uploads")
    app.dependency_overrides[get_session_factory] = lambda: factory
    app.dependency_overrides[get_pipeline] = lambda: pipeline
    app.dependency_overrides[get_settings] = lambda: settings
    yield TestClient(app), factory, pipeline
    app.dependency_overrides.clear()


def test_pasted_text_is_processed_end_to_end(env) -> None:
    client, factory, pipeline = env
    response = client.post("/documents/text", json={"title": "Becas", "text": TEXT})
    assert response.status_code == 202
    body = response.json()
    job = client.get(f"/jobs/{body['job_id']}").json()
    assert job == {"id": body["job_id"], "document_id": body["document_id"], "status": "done",
                   "stage": "saving", "progress": 100, "error": None}  # fmt: skip
    with factory() as s:
        doc = s.get(Document, body["document_id"])
        assert doc.title == "Becas" and doc.source_type == "text"
        assert doc.stats["nodes"] == 4 and doc.stats["relations"] == 1
        assert doc.stats["relations_dropped_bad_quote"] == 0 and doc.stats["knowledge"]["chunks_sent"] >= 1
        types = sorted(n.type for n in s.scalars(select(Node)))
        assert types == ["CONDITION", "ENTITY", "PROCESS", "RULE"]
        relation = s.scalars(select(Relation)).one()
        assert (relation.type, relation.status) == ("INVOLVES", "PROPOSED")
        assert s.scalars(select(Sentence).where(Sentence.predicted_label == "RULE")).first() is not None
    assert len(pipeline.store.nodes) == 4 and pipeline.store.chunks


def test_processing_the_same_document_again_does_not_duplicate_the_graph(env) -> None:
    client, factory, pipeline = env
    doc_id = client.post("/documents/text", json={"text": TEXT}).json()["document_id"]
    with factory() as s:
        s.add(Job(id="again", document_id=doc_id))
        s.commit()
    run_job(factory, "again", Source(title="Texto pegado", text=TEXT), pipeline)
    with factory() as s:
        assert s.get(Job, "again").status == "done"
        assert len(s.scalars(select(Node)).all()) == 4 and len(s.scalars(select(Relation)).all()) == 1
        assert len(s.scalars(select(Evidence).where(Evidence.relation_id.is_not(None))).all()) == 1
    assert len(pipeline.store.nodes) == 4


def test_llm_errors_end_the_job_with_a_readable_message(env) -> None:
    client, factory, _ = env
    app.dependency_overrides[get_pipeline] = lambda: FakePipeline(BrokenProvider())
    job_id = client.post("/documents/text", json={"text": TEXT}).json()["job_id"]
    job = client.get(f"/jobs/{job_id}").json()
    assert job["status"] == "error" and "GEMINI_API_KEY" in job["error"]
    assert job["stage"] == "extracting_knowledge"


def test_a_pdf_upload_is_saved_and_processed(env, tmp_path) -> None:
    client, factory, _ = env
    pdf = pymupdf.open()
    page = pdf.new_page()
    page.insert_text((72, 72), "El solicitante deberá entregar la solicitud firmada.", fontsize=11)
    data = pdf.tobytes()
    response = client.post("/documents", files={"file": ("becas.pdf", data, "application/pdf")})
    assert response.status_code == 202
    body = response.json()
    assert client.get(f"/jobs/{body['job_id']}").json()["status"] == "done"
    assert (tmp_path / "uploads" / f"{body['document_id']}.pdf").read_bytes() == data
    with factory() as s:
        doc = s.get(Document, body["document_id"])
        assert (doc.title, doc.filename, doc.page_count) == ("becas", "becas.pdf", 1)


def test_input_errors(env) -> None:
    client, _, _ = env
    assert client.post("/documents", files={"file": ("a.pdf", b"hola", "application/pdf")}).status_code == 422
    big = b"%PDF" + b"0" * MAX_PDF_BYTES
    assert client.post("/documents", files={"file": ("a.pdf", big, "application/pdf")}).status_code == 413
    assert client.post("/documents/text", json={"text": "   "}).status_code == 422
    assert client.post("/documents/text", json={"text": ""}).status_code == 422
    assert client.get("/jobs/nope").status_code == 404


def test_the_day4_report_summarizes_the_document(env) -> None:
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    from day4_e2e import report

    client, factory, _ = env
    body = client.post("/documents/text", json={"title": "Becas", "text": TEXT}).json()
    with factory() as s:
        text = report(s, s.get(Document, body["document_id"]), s.get(Job, body["job_id"]), "becas")
    assert "Job: `done`" in text and "| RULE | 1 |" in text and "| INVOLVES | 1 |" in text
    assert "descartadas por cita inexistente: 0 (0.0 %)" in text
    assert "—INVOLVES→ **Comité** (ENTITY)" in text and "Evidencia: p. 1: «El comité revisa»" in text
