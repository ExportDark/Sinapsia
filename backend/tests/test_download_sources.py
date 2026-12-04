"""download_sources: a PDF that differs from the versioned manifest is detected (the labels are tied to it)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import download_sources as ds  # noqa: E402


def test_a_new_source_has_nothing_to_compare() -> None:
    assert not ds.sha_changed({}, {"sha256": "abc"})


def test_the_same_pdf_is_not_a_change() -> None:
    assert not ds.sha_changed({"sha256": "abc"}, {"sha256": "abc"})


def test_a_different_pdf_is_a_change() -> None:
    assert ds.sha_changed({"sha256": "abc"}, {"sha256": "def"})
