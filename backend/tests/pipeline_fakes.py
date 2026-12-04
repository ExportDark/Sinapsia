"""Fakes of the pipeline pieces (no e5, no Chroma files, no network), shared by the API tests."""

import re
import zlib

import numpy as np

from app.schemas.extraction import ExtractionResponse
from app.schemas.relating import RelatePairsResponse
from app.services.ai.knowledge.engine import NodeIndex
from app.services.ai.llm.base import LLMError, LLMProvider
from app.services.ai.neural_network.data import CLASSES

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
