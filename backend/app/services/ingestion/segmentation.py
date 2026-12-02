"""Paragraphs, lists and Spanish sentence splitting (DECISIONS §2).

Input: cleaned pages (see cleaning.py). Output: `Unit`s, one per sentence or per list item
(joined with its introductory phrase), each with its page and optional section numeral.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from wordfreq import zipf_frequency

from .cleaning import Page

MIN_KNOWN_ZIPF = 1.0  # wordfreq zipf score from which a joined word counts as a real Spanish word
MAX_TITLE_PARTS = 3  # consecutive headings kept in a section_title
MAX_INTRO_CHARS = 250  # list items are joined with only the tail of a long introduction

# ---------------------------------------------------------------- data


@dataclass(frozen=True)
class Unit:
    text: str
    page: int
    section_ref: str | None = None  # "12.4.1.7" or "Art. 61"
    is_list_unit: bool = False
    section_title: str | None = None  # "CAPITULO III / Habitaciones para los trabajadores"
    list_intro: str | None = None  # trimmed introductory phrase of a list unit (groups repetitive lists)


@dataclass(frozen=True)
class SectionSlice:
    """Keep only the paragraphs between a start and an end heading (regexes, case-sensitive)."""

    start: str
    end: str


@dataclass
class _Para:
    text: str
    page: int
    n_lines: int = 1
    caps: bool = False  # all-caps heading line (TITULO TERCERO, CAPITULO II, …)


# ---------------------------------------------------------------- line classification

_ROMAN = r"(?=[IVXL])(?:XL|L?X{0,3})(?:IX|IV|V?I{0,3})"
_MARKERS: list[tuple[str, re.Pattern[str]]] = [
    ("a", re.compile(r"^(?:\(?([a-zñ])\)(?:\s+|$)|([a-zñ])\.\s+(?=[A-ZÁÉÍÓÚÑ¿]))")),
    ("A", re.compile(r"^\(?([A-ZÑ])\)(?:\s+|$)")),
    ("I", re.compile(rf"^({_ROMAN})\s*(?:\.-|\.|\)|-|–)(?:\s+|$)")),
    ("1", re.compile(r"^(\d{1,2})\s*(?:\.-|\.|\))(?:\s+|$)")),
    ("-", re.compile(r"^[-–—•●▪◦·*](?:\s+|$)")),
]
_NUMERAL_LINE = re.compile(r"^\d+(?:\.\d+)+\.?(?:\s|$)")
_NUMERAL_PREFIX = re.compile(r"^(\d+(?:\.\d+)+)\.?\s+(?=[A-ZÁÉÍÓÚÑ¿¡\"“(\[])")
_ART_SUFFIX = r"(?:\s+(?:BIS|Bis|TER|Ter|QU[AÁ]TER|Qu[aá]ter)(?:\s+\d{1,2})?|\s*-\s*[A-Z](?![a-z]))"
_ARTICLE_PREFIX = re.compile(
    rf"^(?P<kw>ART[ÍI]CULO|Art[íi]culo|ART\.|Art\.)\s*(?P<num>\d{{1,4}})[º°]?(?P<suf>{_ART_SUFFIX})?"
    r"\s*(?P<term>\.-|\.|[-–—:])?\s*"
)
# "ARTÍCULO 61" / "Artículo 73 TER.-" alone on its line: the label of the paragraph that follows
_ARTICLE_ONLY = re.compile(rf"^(?:ART[ÍI]CULO|Art[íi]culo)\s+\d{{1,4}}[º°]?{_ART_SUFFIX}?\s*(?:\.-|\.|[-–—:])?\s*$")
_CONTINUATION_START = re.compile(r"^[(\[“\"'«]*[a-zñáéíóúü]")  # lowercase (maybe after "(") = same sentence
_LABEL_START = re.compile(r"^[A-ZÁÉÍÓÚÑ][^:.;]{0,60}:\s+\S")  # "Adolescentes: Son las personas…"
_CHAPTER = re.compile(r"^(?:cap[íi]tulo|t[íi]tulo|secci[óo]n|libro|anexo|transitorios?)\b", re.IGNORECASE)
_INLINE_BREAK = re.compile(rf"(?<=[:;])\s+(?=(?:[a-zñ]\)|{_ROMAN}[.)]|\d{{1,2}}[.)])\s+\S)")
_TERMINALS = ".!?…:;"
_CLOSERS = "\"'”’»)]"


def _marker(text: str) -> tuple[str, str] | None:
    for kind, rx in _MARKERS:
        m = rx.match(text)
        if m:
            return kind, text[m.end() :].strip()
    return None


def _ends_terminal(text: str) -> bool:
    return text.rstrip(_CLOSERS + " ").endswith(tuple(_TERMINALS))


def _is_caps_line(line: str) -> bool:
    letters = [c for c in line if c.isalpha()]
    return (
        len(line) >= 8
        and len(line.split()) >= 2
        and len(line) <= 140
        and len(letters) >= 5
        and not any(c.islower() for c in letters)
        and not line.rstrip().endswith((".", ";", ":", ","))
    )


def _article_prefix(text: str) -> re.Match[str] | None:
    """Match "Artículo 61.-", "Art. 61.", "ARTÍCULO 61" at the start of `text`.

    Mixed-case forms need a terminator so that "Artículo 5 de la Ley establece…" keeps its text;
    the all-caps heading style ("ARTÍCULO 61") does not.
    """
    m = _ARTICLE_PREFIX.match(text)
    if m and (m.group("term") or m.group("kw").isupper()):
        return m
    return None


def _starts_new_paragraph(line: str) -> bool:
    return bool(_marker(line) or _NUMERAL_LINE.match(line) or _article_prefix(line))


def _join(a: str, b: str) -> str:
    """Join two wrapped lines; hyphenation is resolved afterwards by `_dehyphenate`."""
    return f"{a} {b}"


_SPLIT_WORD = re.compile(r"(?<![\w-])([^\W\d_]+)-\s+([a-záéíóúñü][^\W\d_]*)")


def _build_vocab(pages: list[Page]) -> set[str]:
    return {w.lower() for page in pages for block in page for line in block for w in re.findall(r"[^\W\d_]+", line)}


def _dehyphenate(text: str, vocab: set[str]) -> str:
    """ "proce- dimiento" -> "procedimiento" only if the joined word is known; else "A – B".

    A word is known if it appears elsewhere in the document or wordfreq knows it as Spanish.
    """

    def repl(m: re.Match[str]) -> str:
        left, right = m.group(1), m.group(2)
        joined = (left + right).lower()
        if joined in vocab or zipf_frequency(joined, "es") >= MIN_KNOWN_ZIPF:
            return left + right
        return f"{left} – {right}"

    return _SPLIT_WORD.sub(repl, text)


# ---------------------------------------------------------------- paragraph assembly


def _long_non_heading(para: _Para) -> bool:
    """A one-line block with >= 7 words that does not look like a heading: probably cut mid-sentence."""
    body = _extract_ref(para.text)[1]
    return len(body.split()) >= 7 and not _is_heading(para, body, False)


def _assemble(pages: list[Page], vocab: set[str]) -> list[_Para]:
    paras: list[_Para] = []
    for page_no, page in enumerate(pages, start=1):
        for block in page:
            lines: list[str] = []
            for line in block:
                lines.extend(_INLINE_BREAK.sub("\n", line).split("\n"))
            cur: _Para | None = None
            cur_is_marker = False
            for line in lines:
                if _ARTICLE_ONLY.match(line):  # a label, not a heading: the next lines are its text
                    if cur:
                        paras.append(cur)
                    cur = _Para(line, page_no)
                    cur_is_marker = False
                    continue
                if _is_caps_line(line):
                    if cur:
                        paras.append(cur)
                        cur = None
                    paras.append(_Para(line, page_no, 1, caps=True))
                    continue
                new = _starts_new_paragraph(line)
                if (
                    cur
                    and not new
                    and cur_is_marker
                    and line[:1].isupper()
                    and cur.text.rstrip(_CLOSERS + " ").endswith(".")
                    and (_marker(cur.text) or ("", ""))[1]  # the item already has a body (not a bare "I.")
                ):
                    new = True  # a list item ended with "." and a normal paragraph follows
                if cur and new:
                    paras.append(cur)
                    cur = None
                if cur is None:
                    cur = _Para(line, page_no)
                    cur_is_marker = _marker(line) is not None
                else:
                    cur.text = _join(cur.text, line)
                    cur.n_lines += 1
            if cur:
                paras.append(cur)

    merged: list[_Para] = []
    for p in paras:
        prev = merged[-1] if merged else None
        if prev and not p.caps and _ARTICLE_ONLY.match(prev.text) and not _starts_new_paragraph(p.text):
            prev.text = _join(prev.text, p.text)  # "ARTÍCULO 61" label + its first paragraph
            prev.n_lines += p.n_lines
        elif (
            prev
            and not prev.caps
            and not p.caps
            and not _ends_terminal(prev.text)
            and not _starts_new_paragraph(p.text)
            and (
                _CONTINUATION_START.match(p.text)
                # PyMuPDF also cuts justified paragraphs mid-sentence before a capitalized word
                # ("…Institutos Tecnológicos" / "Descentralizados, son…"). A one-line block is a
                # heading, and "Término: …" opens a new item, so those are not joined.
                or (prev.n_lines >= 2 or prev.text.endswith(",") or _long_non_heading(prev))
                and not _LABEL_START.match(p.text)
            )
        ):
            prev.text = _join(prev.text, p.text)
            prev.n_lines += p.n_lines
        else:
            merged.append(p)
    for p in merged:
        p.text = _dehyphenate(p.text, vocab)
    return merged


# ---------------------------------------------------------------- sentences

_CANDIDATE = re.compile(r"([.!?…]+)([\"'”’»)\]]*)(\s+)")
_ABBR_ALWAYS = {
    "art",
    "arts",
    "fracc",
    "fr",
    "frac",
    "inc",
    "párr",
    "parr",
    "cap",
    "caps",
    "sec",
    "secc",
    "lic",
    "lics",
    "ing",
    "ings",
    "dr",
    "dra",
    "drs",
    "sr",
    "sra",
    "sres",
    "srta",
    "mtro",
    "mtra",
    "prof",
    "profa",
    "dip",
    "sen",
    "c",
    "cía",
    "cia",
    "gral",
    "gob",
    "ej",
    "vs",
    "aprox",
    "av",
    "col",
    "dpto",
    "depto",
    "ed",
    "vol",
    "fig",
    "apdo",
    "ext",
    "ss",
    "esq",
    "ee",
    "dof",
    "cfr",
    "pág",
    "págs",
    "pag",
}
_ABBR_BEFORE_DIGIT = {"no", "nos", "núm", "num", "p", "pp", "tel", "fol", "fr"}
_OPENERS = "¿¡\"“«([‘'"


def _word_before(text: str, idx: int) -> tuple[str, str]:
    m = re.search(r"([^\W\d_]+)$", text[:idx])
    if not m:
        return "", ""
    prev_char = text[m.start() - 1] if m.start() > 0 else " "
    return m.group(1), prev_char


def split_sentences(text: str) -> list[str]:
    """Split Spanish text into sentences without cutting at abbreviations (Art., No., p. ej., …)."""
    text = " ".join(text.split())
    out: list[str] = []
    start = 0
    for m in _CANDIDATE.finditer(text):
        end = m.end()
        if end >= len(text):
            continue
        nxt = text[end]
        if not (nxt.isupper() or nxt.isdigit() or nxt in _OPENERS):
            continue
        if m.group(1) == ".":
            word, prev_char = _word_before(text, m.start())
            wl = word.lower()
            if wl in _ABBR_ALWAYS:
                continue
            if wl in _ABBR_BEFORE_DIGIT and nxt.isdigit():
                continue
            if len(word) == 1 and word.isupper() and prev_char != "." and nxt.isupper():
                continue  # initial: "J. Pérez"
        sentence = text[start : m.end(2)].strip()
        if sentence:
            out.append(sentence)
        start = end
    tail = text[start:].strip()
    if tail:
        out.append(tail)
    return out


# ---------------------------------------------------------------- list introductions


def _trim_intro(intro: str, limit: int = MAX_INTRO_CHARS) -> str:
    """The last sentence of an introduction; if it exceeds `limit`, cut at a clause boundary.

    Clauses end with "," ";" or ":". They are taken from the end while the tail still fits in
    `limit`, so the result starts at the beginning of a clause (never mid-word, never cut by a
    character count) and still ends with ":". A last clause longer than `limit` is kept whole.
    """
    intro = " ".join(intro.split())
    sentences = split_sentences(intro)
    last = sentences[-1] if sentences else intro
    if len(last) <= limit:
        return last
    kept: list[str] = []
    total = 0
    for clause in reversed(re.split(r"(?<=[,;:])\s+", last)):
        added = len(clause) + (1 if kept else 0)
        if kept and total + added > limit:
            break
        kept.append(clause)
        total += added
    return " ".join(reversed(kept))


# ---------------------------------------------------------------- headings and numerals


def _extract_ref(text: str) -> tuple[str | None, str]:
    """Split a leading section numeral ("12.4.1.7") or article prefix ("Artículo 61.-") off `text`.

    Returns (section_ref, rest); articles are normalized to "Art. 61", "Art. 73 TER", "Art. 29-A".
    """
    m = _NUMERAL_PREFIX.match(text)
    if m:
        return m.group(1), text[m.end() :].strip()
    m = _article_prefix(text)
    if m:
        suffix = re.sub(r"\s+", " ", (m.group("suf") or "").strip())
        suffix = re.sub(r"^-\s*", "-", suffix) if suffix.startswith("-") else (f" {suffix}" if suffix else "")
        return f"Art. {m.group('num')}{suffix}", text[m.end() :].strip()
    return None, text


def _title_ratio(text: str) -> float:
    words = [w for w in re.findall(r"[^\W\d_]+", text) if len(w) > 3]
    if not words:
        return 0.0
    return sum(w[0].isupper() for w in words) / len(words)


def _is_heading(para: _Para, text: str, prev_heading: bool) -> bool:
    if para.caps:
        return True
    if not text or _ends_terminal(text):
        return False
    n_words = len(text.split())
    if _CHAPTER.match(text) and n_words <= 12 and para.n_lines <= 2:  # "Capítulo VII" + "De las operaciones…"
        return True
    if para.n_lines != 1:
        return False
    if n_words <= 14 and _title_ratio(text) >= 0.6:
        return True
    return prev_heading and n_words <= 12


# ---------------------------------------------------------------- slicing


def _slice_section(paras: list[_Para], section: SectionSlice) -> list[_Para]:
    start_rx, end_rx = re.compile(section.start), re.compile(section.end)
    starts = [i for i, p in enumerate(paras) if start_rx.match(p.text)]
    if not starts:
        raise ValueError(f"section start not found: {section.start!r}")
    best: tuple[int, int] | None = None
    for s in starts:  # a table of contents would give a tiny span; keep the widest one
        e = next((j for j in range(s + 1, len(paras)) if end_rx.match(paras[j].text)), len(paras))
        if best is None or e - s > best[1] - best[0]:
            best = (s, e)
    assert best is not None
    return paras[best[0] : best[1]]  # keep the start heading: it makes its subtitle a heading too


# ---------------------------------------------------------------- units


@dataclass
class _Level:
    kind: str
    intro: str
    section_ref: str | None


@dataclass
class _Carry:
    """A phrase ending in ":" waiting to see whether list items follow."""

    text: str
    page: int
    section_ref: str | None
    kind: str | None  # marker kind of the item that produced it; None for a plain paragraph
    intro: str | None = None  # list introduction of the item that produced it (list units only)


def _build_units(paras: list[_Para]) -> list[Unit]:
    units: list[Unit] = []
    stack: list[_Level] = []
    carry: _Carry | None = None
    prev_heading = False
    current_title: str | None = None  # section_title of the units that follow
    pending_titles: list[str] = []  # consecutive headings not yet followed by body text

    def adopt_titles() -> None:
        nonlocal current_title, pending_titles
        if pending_titles:
            current_title = " / ".join(pending_titles[-MAX_TITLE_PARTS:])
            pending_titles = []

    def emit(text: str, page: int, ref: str | None, is_list: bool = False, intro: str | None = None) -> None:
        text = " ".join(text.split())
        if sum(c.isalpha() for c in text) >= 6:
            units.append(Unit(text, page, ref, is_list, current_title, intro if is_list else None))

    def flush_carry() -> None:
        nonlocal carry
        if carry:
            emit(carry.text, carry.page, carry.section_ref, carry.kind is not None, carry.intro)
            carry = None

    def plain(text: str, page: int, ref: str | None) -> None:
        nonlocal carry
        sentences = split_sentences(text)
        if sentences and sentences[-1].rstrip().endswith(":"):
            for s in sentences[:-1]:
                emit(s, page, ref)
            carry = _Carry(sentences[-1], page, ref, None)
        else:
            for s in sentences:
                emit(s, page, ref)

    for p in paras:
        if p.caps:
            flush_carry()
            stack = []
            prev_heading = True
            pending_titles.append(p.text)
            continue

        mk = _marker(p.text)
        if mk:
            kind, body = mk
            if not body:
                continue
            adopt_titles()
            if carry is not None:
                if carry.kind is None:
                    stack = [_Level(kind, _trim_intro(carry.text), carry.section_ref)]
                    carry = None
                elif kind != carry.kind:
                    stack.append(_Level(kind, _trim_intro(carry.text), carry.section_ref))
                    carry = None
                else:
                    flush_carry()
            prev_heading = False
            if not stack:
                plain(body, p.page, None)  # marker without an introductory phrase
                continue
            kinds = [lv.kind for lv in stack]
            if kind != stack[-1].kind and kind in kinds:
                del stack[kinds.index(kind) + 1 :]
            level = stack[-1]
            full = f"{level.intro} {body}"
            if body.rstrip().endswith(":"):
                carry = _Carry(full, p.page, level.section_ref, kind, level.intro)  # may introduce a sub-list
            else:
                emit(full, p.page, level.section_ref, True, level.intro)
            continue

        flush_carry()
        stack = []
        ref, body = _extract_ref(p.text)
        if _is_heading(p, body, prev_heading):
            prev_heading = True
            pending_titles.append(p.text)
            continue
        prev_heading = False
        adopt_titles()
        plain(body, p.page, ref)

    flush_carry()
    return units


def segment(pages: list[Page], section: SectionSlice | None = None) -> list[Unit]:
    paras = _assemble(pages, _build_vocab(pages))
    if section:
        paras = _slice_section(paras, section)
    return _build_units(paras)
