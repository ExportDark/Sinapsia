"""Input checks shared by the API schemas."""

from __future__ import annotations

from typing import Annotated

from pydantic import AfterValidator


def _no_lone_surrogates(value: str) -> str:
    # JSON allows "\ud800", but it cannot be encoded to UTF-8: it would be a 500 when saved or sent to the model
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        raise ValueError("El texto trae caracteres que no son válidos en UTF-8") from None
    return value


CleanStr = Annotated[str, AfterValidator(_no_lone_surrogates)]
