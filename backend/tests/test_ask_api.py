"""POST /ask: retrieval, graph context, verified citations and the "no evidence" answer. Fakes, no network."""

from pipeline_fakes import TEXT, BrokenProvider, FakePipeline, FakeProvider

from app.api.documents import get_pipeline
from app.main import app
from app.schemas.answer import AnswerResponse
from app.services.ai.rag.answer import MAX_QUOTE_CHARS, NO_EVIDENCE, Reference, _shorten, number_citations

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
    assert body["has_evidence"] is True and body["answer"] == "Respuesta [1]."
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
        {"answer": "Inventado [1].", "has_evidence": True,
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


def _ref(n: int) -> Reference:
    return Reference(document_id="d", document_title=f"Doc {n}", page=n, chunk_id=f"c{n}", quote=f"cita {n}")


def test_citations_are_numbered_in_order_of_appearance_and_the_references_follow() -> None:
    verified = {2: _ref(2), 4: _ref(4), 5: _ref(5)}  # fragments 1 and 3 had no verified quote
    answer, references = number_citations("Primero [4]. Luego [1, 2] y [3] y otra vez [4].", verified)
    assert answer == "Primero [1]. Luego [2] y y otra vez [1]."
    assert [r.chunk_id for r in references] == ["c4", "c2", "c5"]  # [1]=c4, [2]=c2; c5 never marked goes last


def test_file_names_in_the_text_are_removed() -> None:
    answer, references = number_citations("Se requiere el 80 % [TecNM cap. 12, p. 5] [1].", {1: _ref(1)})
    assert answer == "Se requiere el 80 % [1]."
    assert len(references) == 1


def test_a_long_quote_is_cut_at_a_word() -> None:
    quote = " ".join(["palabra"] * 80)
    short = _shorten(quote)
    assert len(short) <= MAX_QUOTE_CHARS + 1 and short.endswith("…") and not short.endswith(" …")
    assert _shorten("corta") == "corta"
