"""POST /ask: retrieval, graph context, verified citations and the "no evidence" answer. Fakes, no network."""

from pipeline_fakes import TEXT, BrokenProvider, FakePipeline, FakeProvider

from app.api.documents import get_pipeline
from app.main import app
from app.schemas.answer import AnswerResponse
from app.services.ai.rag.answer import NO_EVIDENCE

LIBRARY = """Reglamento de la biblioteca

El usuario deberá devolver los libros prestados en un plazo de siete días naturales.
"""


class ScriptedAnswer(FakeProvider):
    """Extraction like FakeProvider; questions get the scripted answer."""

    def __init__(self, answer: dict) -> None:
        super().__init__()
        self.answer = answer

    def generate(self, prompt, response_model):
        if response_model is AnswerResponse:
            self.prompts.append(prompt)
            return response_model.model_validate(self.answer)
        return super().generate(prompt, response_model)


def _load(client) -> tuple[str, str]:
    becas = client.post("/documents/text", json={"title": "Becas", "text": TEXT}).json()["document_id"]
    library = client.post("/documents/text", json={"title": "Biblioteca", "text": LIBRARY}).json()["document_id"]
    return becas, library


def test_answer_carries_verified_references_and_the_graph_context(env) -> None:
    client, _, pipeline = env
    becas, _ = _load(client)
    response = client.post("/ask", json={"question": "¿Qué debe entregar el solicitante de la beca?"})
    assert response.status_code == 200
    body = response.json()
    assert body["has_evidence"] is True and body["answer"] == "Respuesta [Becas, p. 1]."
    assert len(body["references"]) == 1  # the citation of a fragment that does not exist is dropped
    ref = body["references"][0]
    assert (ref["document_id"], ref["document_title"], ref["page"]) == (becas, "Becas", 1)
    assert ref["quote"] in TEXT.replace("\n\n", " ")
    assert body["nodes"]  # nodes linked to the retrieved chunks
    prompt = pipeline.provider().prompts[-1]
    assert "### FRAGMENTO 1 [Becas, p. 1]" in prompt and "PREGUNTA\n¿Qué debe entregar" in prompt
    assert "—INVOLVES→ «Comité»" in prompt  # relations of the linked nodes go as context


def test_document_id_limits_the_search(env) -> None:
    client, _, pipeline = env
    _, library = _load(client)
    body = client.post("/ask", json={"question": "¿Qué debe entregar el solicitante?", "document_id": library}).json()
    assert body["references"][0]["document_id"] == library
    assert "Becas" not in pipeline.provider().prompts[-1].split("CONTEXTO: FRAGMENTOS")[1].split("PREGUNTA")[0]


def test_unverified_or_missing_evidence_becomes_no_evidence(env) -> None:
    client, _, _ = env
    for answer in (
        {"answer": "Inventado [Becas, p. 1].", "has_evidence": True,
         "citations": [{"fragment": 1, "quote": "El alumno podrá faltar sin justificar."}]},
        {"answer": "No hay datos.", "has_evidence": False, "citations": []},
    ):  # fmt: skip
        app.dependency_overrides[get_pipeline] = lambda a=answer: FakePipeline(ScriptedAnswer(a))
        _load(client)
        body = client.post("/ask", json={"question": "¿Cuánto cuesta el estacionamiento?"}).json()
        assert body == {"answer": NO_EVIDENCE, "references": [], "nodes": [], "has_evidence": False}


def test_nothing_indexed_answers_without_calling_the_model(env) -> None:
    client, _, pipeline = env
    body = client.post("/ask", json={"question": "¿Qué requisitos hay?"}).json()
    assert body["has_evidence"] is False and body["answer"] == NO_EVIDENCE
    assert pipeline.provider().prompts == []


def test_errors(env) -> None:
    client, _, pipeline = env
    assert client.post("/ask", json={"question": "  "}).status_code == 422
    assert client.post("/ask", json={"question": ""}).status_code == 422
    assert client.post("/ask", json={"question": "¿Algo?", "document_id": "nope"}).status_code == 404
    _load(client)
    broken = FakePipeline(BrokenProvider())
    broken.store = pipeline.store  # chunks already indexed; only the model fails
    app.dependency_overrides[get_pipeline] = lambda: broken
    response = client.post("/ask", json={"question": "¿Qué debe entregar el solicitante?"})
    assert response.status_code == 503 and "GEMINI_API_KEY" in response.json()["detail"]
