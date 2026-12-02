"""Noise filter (DECISIONS §2): the single `is_noise` function.

Used the same way when preparing the dataset and at inference time. It only *flags*: nothing is
deleted. Every rule errs on the side of "not noise" (a real rule thrown away costs more than a
noisy row that reaches the labeler), so the verb detector in particular is deliberately generous.
"""

from __future__ import annotations

import re

from wordfreq import zipf_frequency

MIN_SENTENCE_WORDS = 2  # a single word is never a sentence
MIN_WORDS = 4  # below this, a verb and a closing mark are required
MAX_DIGIT_SYMBOL_SHARE = 0.35
MIN_TABLE_TOKENS = 5
MAX_CELL_LIKE_SHARE = 0.50  # a row, not a sentence citing a few numbers
MIN_CAPITAL_SHARE = 0.80  # list of proper names: share of capitalized words (plus an entity marker)
# "Elabora" -> "elaborar", "Turna" -> "turnar": the first word is a verb if its infinitive is known.
# Deliberately low: a noun that slips through is harmless, a lost procedure step is not.
MIN_INFINITIVE_ZIPF = 1.5
MIN_TITLE_WORDS = 3  # title-like text: at least this many content words, mostly capitalized, no verb

# Spanish function words: short tokens that do not make a "cell-like" row.
_FUNCTION_WORDS = {
    "a",
    "al",
    "de",
    "del",
    "el",
    "en",
    "es",
    "la",
    "las",
    "le",
    "lo",
    "los",
    "me",
    "mi",
    "no",
    "o",
    "u",
    "y",
    "e",
    "se",
    "si",
    "su",
    "te",
    "tu",
    "un",
    "una",
    "ya",
    "por",
    "con",
    "sin",
    "que",
    "ha",
    "he",
    "va",
    "ve",
    "ni",
    "yo",
    "ser",
}
# Very frequent conjugated verbs/auxiliaries (domain-neutral).
_VERBS = {
    "es",
    "son",
    "era",
    "eran",
    "fue",
    "fueron",
    "será",
    "serán",
    "sea",
    "sean",
    "ser",
    "está",
    "están",
    "estará",
    "estarán",
    "hay",
    "habrá",
    "ha",
    "han",
    "había",
    "debe",
    "deben",
    "deberá",
    "deberán",
    "debía",
    "puede",
    "pueden",
    "podrá",
    "podrán",
    "podría",
    "tiene",
    "tienen",
    "tendrá",
    "tendrán",
    "tenga",
    "tengan",
    "se",
    "existe",
    "existen",
    "corresponde",
    "corresponden",
    "procede",
    "proceden",
    "consiste",
    "consisten",
    "contiene",
    "contienen",
    "incluye",
    "incluyen",
    "requiere",
    "requieren",
    "establece",
    "establecen",
    "señala",
    "señalan",
    "indica",
    "indican",
    "realiza",
    "realizan",
    "queda",
    "quedan",
    "queden",
    "aplica",
    "aplican",
    "permite",
    "permiten",
    "obliga",
    "obligan",
    "prohíbe",
    "prohíben",
    "cuenta",
    "cuentan",
    "entiende",
    "entienden",
    "considera",
    "consideran",
    "dispone",
    "disponen",
    "opera",
    "operan",
    "genera",
    "generan",
    "debiere",
    "hubiere",
    "da",
    "dan",
    "ve",
    "van",
    "hace",
    "hacen",
    "dice",
    "dicen",
}
# Unambiguous verbal endings (future, preterite, imperfect, conditional).
_VERB_SUFFIX = re.compile(
    r"(?:ará|erá|irá|arán|erán|irán|aron|ieron|ía|ían|aba|aban|aría|arían|ería|erían|iría|irían|ó)$"
)
_FIRST_WORD = re.compile(r"[^\W\d_]+")
_CUE_START = re.compile(
    r"^(?:cuando|si|siempre que|en caso de|salvo|excepto|a menos que|con excepci[óo]n de|"
    r"una vez|previo|mientras|para|quien|quienes)\b",
    re.IGNORECASE,
)
_CLOSING = re.compile(r"[.;:?!…][\"'”’»)\]]*\s*$")
_WORD = re.compile(r"[^\W\d_]+(?:['’-][^\W\d_]+)*", re.UNICODE)
_NUMBER = re.compile(r"^[\d.,/:%$-]+$")
_BLANKS = re.compile(r"_{3,}")  # "Desempeño Extemporáneo_____%": a form field, never prose
_CODE_START = re.compile(r"^[A-ZÁÉÍÓÚÑ]{1,6}(?:[-/][A-Z0-9]{1,8})+\b")  # "FO-CON-02, …", "S/N …"
_PUNCT_OK = set(".,;:¿?¡!()\"'“”‘’-–—/")


def _tokens(text: str) -> list[str]:
    return text.split()


def _digit_symbol_share(text: str) -> float:
    chars = [c for c in text if not c.isspace()]
    if not chars:
        return 1.0
    odd = sum(c.isdigit() or not (c.isalnum() or c in _PUNCT_OK) for c in chars)
    return odd / len(chars)


def _cell_like_share(tokens: list[str]) -> float:
    """Share of tokens that are loose numbers or 1–2 letter fragments (not function words)."""
    cells = 0
    for t in tokens:
        core = t.strip(".,;:()\"'“”")
        if not core:
            cells += 1
        elif _NUMBER.match(core) and any(c.isdigit() for c in core):
            cells += 1
        elif len(core) <= 2 and core.lower() not in _FUNCTION_WORDS:
            cells += 1
    return cells / max(len(tokens), 1)


def _first_word_is_verb(text: str) -> bool:
    """3rd-person present at the start ("Elabora propuesta de oficio"): its infinitive is a common verb."""
    m = _FIRST_WORD.match(text.strip())
    word = m.group(0).lower() if m else ""
    if len(word) < 4:
        return False
    if word.endswith("an") or word.endswith("en"):
        stem, endings = word[:-2], ("ar",) if word.endswith("an") else ("er", "ir")
    elif word.endswith("a") or word.endswith("e"):
        stem, endings = word[:-1], ("ar",) if word.endswith("a") else ("er", "ir")
    else:
        return False
    return any(zipf_frequency(stem + end, "es") >= MIN_INFINITIVE_ZIPF for end in endings)


def _first_word_is_infinitive(text: str) -> bool:
    """A step written as an infinitive ("Aplicar las competencias…", "Registrar el trámite")."""
    m = _FIRST_WORD.match(text.strip())
    word = m.group(0).lower() if m else ""
    return len(word) >= 5 and word.endswith(("ar", "er", "ir")) and zipf_frequency(word, "es") >= MIN_INFINITIVE_ZIPF


def has_apparent_verb(text: str, *, strict: bool = False) -> bool:
    """Generous check for a conjugated verb; used only together with 'no closing punctuation'.

    `strict` drops the suffix rule (nouns like "tecnología" end in "-ía"); it is used when the
    verdict would be "noise", so that only clear verbs veto a list of names.
    """
    if _first_word_is_verb(text):
        return True
    if not strict and _CUE_START.match(text.strip()):
        return True  # condition/exception openers of DECISIONS §3: the verb is a subjunctive we may not see
    for w in _WORD.findall(text.lower()):
        if w in _VERBS or (not strict and len(w) > 4 and _VERB_SUFFIX.search(w)):
            return True
    return False


def _too_short(text: str, tokens: list[str]) -> bool:
    """One word, or fewer than MIN_WORDS words that lack a conjugated verb or a closing mark.

    "No procede." and "Queda prohibido fumar." are short but complete rules, so they pass.
    """
    if len(tokens) < MIN_SENTENCE_WORDS:
        return True
    return len(tokens) < MIN_WORDS and (not has_apparent_verb(text) or not _CLOSING.search(text))


# Marks of an organization name: legal suffix, "&", or an acronym/code in parentheses.
_ENTITY_MARKER = re.compile(
    r"\b(?:S\.\s?A\.?|A\.\s?C\.?|C\.\s?V\.?|S\.\s?C\.?|S\.\s?de\s?R\.\s?L\.?)(?=\W|$)"
    r"|&|\([A-ZÁÉÍÓÚÑ]{2,}[^()]{0,40}\)"  # "(IPN)", "(SE-PR-A-700-002)", "(CANACO-SERVYTUR Colima)"
)


def _looks_like_names(body: str) -> bool:
    """A list of proper names (companies, institutions): an entity marker, no clear verb and mostly
    capitalized words. Title-cased requirements ("Acta de Nacimiento") or acronym definitions
    ("IPSP: Instrucciones de Pago…") carry no marker, so they are kept."""
    if not _ENTITY_MARKER.search(body) or has_apparent_verb(body, strict=True):
        return False
    words = [w for w in _WORD.findall(body) if len(w) > 3 and w.lower() not in _FUNCTION_WORDS]
    if not words:
        return False
    return sum(w[0].isupper() for w in words) / len(words) >= MIN_CAPITAL_SHARE


def _looks_like_title(text: str) -> bool:
    """A heading closed with a period ("Dirección de Administración de Remuneraciones."): no verb,
    and almost every content word capitalized. A rule is rarely written in Title Case."""
    words = [w for w in _WORD.findall(text) if len(w) > 3 and w.lower() not in _FUNCTION_WORDS]
    if len(words) < MIN_TITLE_WORDS or has_apparent_verb(text) or _first_word_is_infinitive(text):
        return False
    return sum(w[0].isupper() for w in words) / len(words) >= MIN_CAPITAL_SHARE


def _item_body(text: str, list_intro: str | None) -> str:
    """The item of a joined list unit (the unit is `list_intro + " " + item`)."""
    if list_intro and text.startswith(list_intro):
        return text[len(list_intro) :].strip()
    return text


def is_noise(text: str, *, is_list_unit: bool = False, list_intro: str | None = None) -> tuple[bool, str | None]:
    """Return (flag, reason).

    A joined list unit is judged by its item only (`list_intro` tells where the item starts) and
    only as noise when the item is digits/symbols, a table row or a list of proper names. A
    requirement, document or step without verb or closing mark ("Requisitos: Acta de nacimiento")
    is not noise.
    """
    text = " ".join(text.split())
    if is_list_unit:
        body = _item_body(text, " ".join(list_intro.split()) if list_intro else None)
        tokens = _tokens(body)
        if _digit_symbol_share(body) > MAX_DIGIT_SYMBOL_SHARE:
            return True, "digits_symbols"
        if len(tokens) >= MIN_TABLE_TOKENS and _cell_like_share(tokens) >= MAX_CELL_LIKE_SHARE:
            return True, "table_row"
        if _looks_like_names(body):
            return True, "proper_names"
        return False, None

    tokens = _tokens(text)
    if _too_short(text, tokens):
        return True, "too_short"
    if _digit_symbol_share(text) > MAX_DIGIT_SYMBOL_SHARE:
        return True, "digits_symbols"
    if len(tokens) >= MIN_TABLE_TOKENS and _cell_like_share(tokens) >= MAX_CELL_LIKE_SHARE:
        return True, "table_row"
    if not _CLOSING.search(text) and not has_apparent_verb(text):
        return True, "no_verb_no_closing"
    if (_BLANKS.search(text) or _CODE_START.match(text)) and not has_apparent_verb(text):
        return True, "form_remnant"
    if _looks_like_title(text):
        return True, "title_only"
    return False, None
