"""Wide & Deep head, regularized training, chunk filter, seed-ensemble classifier and its integration with
ingestion. Fake embedder and fake classifier: no model download, no network, no dataset."""

import re

import numpy as np
import pytest
import torch
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import create_db_engine, init_db
from app.models import Chunk, Document, Sentence
from app.services.ai.embeddings.e5 import MODEL_NAME
from app.services.ai.neural_network import lexical, mlp
from app.services.ai.neural_network.classifier import (
    DEFAULT_FILE,
    V1_FILE,
    SentenceClassifier,
    build_head,
    flags_version,
)
from app.services.ai.neural_network.data import CLASSES
from app.services.ai.neural_network.filtering import ChunkView, chunk_goes_to_llm, find_threshold, simulate
from app.services.ai.neural_network.lexical import N_FLAGS
from app.services.ai.neural_network.wide_deep import WideDeep
from app.services.ingestion.service import classify_document, ingest_text, save_ingested

IN_DIM = 384 + N_FLAGS
OTHER = CLASSES.index("OTHER")


# ------------------------------------------------------------------ Wide & Deep and regularized training


def test_wide_deep_outputs_five_logits_and_is_wide_plus_deep() -> None:
    torch.manual_seed(0)
    model = WideDeep(IN_DIM, hidden=64, dropout=0.3).eval()
    x = torch.randn(7, IN_DIM)
    assert model(x).shape == (7, 5)
    assert torch.allclose(model(x), model.wide(x) + model.deep(x))


def test_wide_deep_with_the_deep_part_at_zero_is_the_linear_model() -> None:
    model = WideDeep(IN_DIM, hidden=64).eval()
    for p in model.deep.parameters():
        torch.nn.init.zeros_(p)
    x = torch.randn(5, IN_DIM)
    assert torch.allclose(model(x), model.wide(x))


def test_regularized_training_learns_a_separable_problem() -> None:
    rng = np.random.default_rng(0)
    y = np.repeat(np.arange(5), 40)
    centers = rng.normal(size=(5, IN_DIM)).astype(np.float32)
    x = (centers[y] + 0.3 * rng.normal(size=(200, IN_DIM))).astype(np.float32)
    torch.manual_seed(0)
    model = build_head({"kind": "widedeep", "hidden": 64, "dropout": 0.3}, IN_DIM)
    result = mlp.fit_model(
        model, (torch.from_numpy(x),), y, np.ones(200, dtype=np.float32),
        epochs=15, weight_decay=1e-3, label_smoothing=0.1, seed=0,
    )  # fmt: skip
    assert (mlp.predict_proba(result.model, (torch.from_numpy(x),)).argmax(1) == y).mean() > 0.95


def test_build_head_rejects_an_unknown_kind() -> None:
    with pytest.raises(ValueError):
        build_head({"kind": "nope"}, IN_DIM)


# ------------------------------------------------------------------ chunk filter


def test_a_chunk_is_skipped_only_if_every_sentence_is_noise_or_confident_other() -> None:
    assert not chunk_goes_to_llm([True, False], [1.0, 0.9], 0.8)  # noise + OTHER 0.9 >= 0.8
    assert chunk_goes_to_llm([True, False], [1.0, 0.79], 0.8)  # OTHER but not confident enough
    assert chunk_goes_to_llm([False, False], [0.95, 0.1], 0.8)  # one useful sentence is enough
    assert not chunk_goes_to_llm([True, True], [1.0, 1.0], 0.8)  # all noise
    with pytest.raises(ValueError):
        chunk_goes_to_llm([False], [0.9], 0.5)


def _chunk(p_other: list[float], useful: list[bool]) -> ChunkView:
    return ChunkView(np.zeros(len(p_other), dtype=bool), np.array(p_other), np.array(useful))


def test_the_threshold_rises_until_the_leakage_is_within_two_percent() -> None:
    chunks = [_chunk([0.99], [False]) for _ in range(60)]  # confident OTHER, nothing useful
    chunks += [_chunk([0.85], [True]) for _ in range(3)]  # a useful chunk the network thinks is OTHER at 0.85
    chunks += [_chunk([0.1], [True]) for _ in range(40)]  # useful and recognized
    first = simulate(chunks, 0.8)
    assert first["lost"] == 3 and first["leakage"] > 0.02
    chosen, tried = find_threshold(chunks)
    assert chosen["threshold"] == 0.9 and chosen["leakage"] == 0.0
    assert [t["threshold"] for t in tried] == [0.8, 0.85, 0.9]
    assert chosen["skipped"] == 60 and chosen["saved"] == pytest.approx(60 / 103)


# ------------------------------------------------------------------ the classifier file


class FakeEmbedder:
    def __init__(self, dims: int = 384) -> None:
        self.dims = dims

    def embed(self, texts: list[str]) -> np.ndarray:
        rng = np.random.default_rng(len(texts))
        return rng.normal(size=(len(texts), self.dims)).astype(np.float32)


def _save(path, config: dict, flags: str, seeds=(42, 43)) -> None:
    states = []
    for seed in seeds:
        torch.manual_seed(seed)
        states.append(build_head(config, IN_DIM).state_dict())
    metadata = {
        "config": config,
        "in_dim": IN_DIM,
        "threshold": 0.85,
        "flags": {"version": flags},
        "seeds": list(seeds),
        "embedding_model": MODEL_NAME,
    }
    torch.save({"state_dicts": states, "metadata": metadata}, path)


def test_the_classifier_averages_its_seeds_and_reads_its_threshold(tmp_path) -> None:
    config = {"kind": "widedeep", "hidden": 64, "dropout": 0.3}
    _save(tmp_path / "c.pt", config, flags_version())
    clf = SentenceClassifier.load(tmp_path / "c.pt", embedder=FakeEmbedder())
    texts = ["El alumno deberá inscribirse.", "Se envía el oficio.", "Fin."]
    probs = clf.predict_proba(texts)
    assert probs.shape == (3, 5) and np.allclose(probs.sum(1), 1.0, atol=1e-5)
    assert clf.threshold == 0.85 and len(clf.models) == 2
    assert [label in CLASSES for label, _ in clf.predict(texts)] == [True] * 3
    assert clf.predict_proba([]).shape == (0, 5)


def test_a_classifier_trained_with_other_flags_is_refused(tmp_path) -> None:
    _save(tmp_path / "c.pt", {"kind": "mlpreg", "hidden": 64, "dropout": 0.3}, "0123456789ab")
    with pytest.raises(ValueError, match="flags"):
        SentenceClassifier.load(tmp_path / "c.pt", embedder=FakeEmbedder())


@pytest.mark.parametrize("file_name", [V1_FILE, DEFAULT_FILE])
def test_the_committed_classifiers_load_with_the_current_flags(file_name: str) -> None:
    """trained_models/classifier_v2.pt is the system's classifier (v1 is kept to compare): a change to the flags
    that would refuse them must fail here, in CI, and not when the app starts."""
    path = get_settings().trained_models_dir / file_name
    clf = SentenceClassifier.load(path, embedder=FakeEmbedder(dims=_saved_dims(path)))
    assert clf.metadata["flags"]["names"] == list(lexical.FLAGS)
    assert clf.metadata["in_dim"] == _saved_dims(path) + N_FLAGS and 0.5 < clf.threshold < 1.0
    probs = clf.predict_proba(["El alumno deberá inscribirse.", "Se envía el oficio."])
    assert probs.shape == (2, 5) and np.allclose(probs.sum(1), 1.0, atol=1e-5)


def _saved_dims(path) -> int:
    return torch.load(path, map_location="cpu", weights_only=False)["metadata"]["in_dim"] - N_FLAGS


def test_the_classifier_embeds_with_the_encoder_named_in_its_metadata(tmp_path) -> None:
    """RAG and the knowledge engine keep e5-small; the classifier brings its own encoder (no model is loaded here:
    the embedder is lazy)."""
    _save(tmp_path / "c.pt", {"kind": "mlp"}, flags_version())
    clf = SentenceClassifier.load(tmp_path / "c.pt")
    assert clf.embedder.model_name == clf.metadata["embedding_model"]
    metadata = {**clf.metadata, "embedding_model": "intfloat/multilingual-e5-large"}
    assert SentenceClassifier(clf.models, metadata).embedder.model_name == "intfloat/multilingual-e5-large"


def test_the_flags_version_hashes_the_patterns_not_the_file(monkeypatch) -> None:
    before = flags_version()
    name = next(iter(lexical.FLAGS))
    changed = dict(lexical.FLAGS)
    changed[name] = re.compile(changed[name].pattern + "|otra_cosa", changed[name].flags)
    monkeypatch.setattr(lexical, "FLAGS", changed)
    assert flags_version() != before


# ------------------------------------------------------------------ integration with ingestion


class FakeClassifier:
    """P(OTHER) = 0.95 for sentences that mention 'Antecedentes', 0.1 for the rest."""

    threshold = 0.8

    def predict_proba(self, texts: list[str]) -> np.ndarray:
        out = np.full((len(texts), 5), 0.1, dtype=np.float32)
        for i, t in enumerate(texts):
            out[i] = [0.0125, 0.0125, 0.0125, 0.0125, 0.95] if "Antecedentes" in t else [0.6, 0.1, 0.1, 0.1, 0.1]
        return out


def test_classify_document_fills_predictions_and_skips_only_chunks_without_useful_sentences() -> None:
    other_block = " ".join(f"Antecedentes históricos del caso número {i} de la institución." for i in range(40))
    useful_block = " ".join(f"El estudiante deberá entregar el informe {i} antes del cierre." for i in range(40))
    engine = create_db_engine("sqlite:///:memory:")
    init_db(engine)
    with Session(engine) as session:
        doc = save_ingested(session, ingest_text(other_block + "\n\n" + useful_block, title="t"))
        stats = classify_document(session, doc.id, FakeClassifier())
        chunks = list(session.scalars(select(Chunk).where(Chunk.document_id == doc.id).order_by(Chunk.ordinal)))
        sentences = list(session.scalars(select(Sentence).where(Sentence.document_id == doc.id)))
        assert {c.sent_to_llm for c in chunks} == {True, False}  # the block of OTHER is skipped, the useful one is not
        assert stats["chunks"] == len(chunks) and 0 < stats["chunks_skipped"] < len(chunks)
        assert all(s.predicted_label is not None for s in sentences)
        assert all(s.confidence is None for s in sentences if s.is_noise)
        assert session.get(Document, doc.id).stats["filter"]["threshold"] == 0.8
        skipped = [c for c in chunks if not c.sent_to_llm]
        assert all("Antecedentes" in c.text and "estudiante" not in c.text for c in skipped)
