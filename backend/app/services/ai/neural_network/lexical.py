"""Binary lexical flags for the classifier input (day 3, DECISIONS §3).

General Spanish connectors and verb forms, not tied to a domain: exception, requirement, duty/permission
and process-step markers. They are concatenated to the e5 embedding because e5 averages meaning and barely
tells apart a word like "salvo" or "siempre y cuando", which is what defines EXCEPTION and CONDITION.
The process-step flags are heuristics (verb forms at the start of the sentence); the network weighs them.
"""

from __future__ import annotations

import re

import numpy as np

_F = re.IGNORECASE
_START = r"^[\W\d_]*"  # skip numbering and bullets at the start

# A word at the start that is not a verb: articles, prepositions, conjunctions, demonstratives, quantifiers.
_NOT_VERB = (
    "el|la|los|las|un|una|unos|unas|lo|al|del|de|en|por|para|con|sin|sobre|ante|entre|hasta|desde|que|y|o|e|u|"
    "se|su|sus|mi|tu|nuestra|esta|este|estos|estas|esa|ese|dicha|dicho|dichas|dichos|toda|todo|todas|todos|cada|"
    "otra|otro|mas|menos|como|cuando|si|donde|segun|ademas|asimismo|tambien|requisitos|nota|articulo"
)

FLAGS: dict[str, re.Pattern[str]] = {
    # exception markers
    "exc_salvo": re.compile(
        r"\b(salvo|excepto|a excepci[oó]n de|con excepci[oó]n de|a menos que|sin perjuicio de)\b", _F
    ),
    "exc_exceptua": re.compile(r"\bexcept[uú]{1,2}\w*|\bexcluy\w+|\bquedan? fuera\b|\bno se consider\w+", _F),
    "exc_no_aplica": re.compile(
        r"\bno (aplica|aplican|ser[aá]n? aplicables?|es aplicable|son aplicables|se aplicar[aá]n?|estar[aá]n? obligad\w+|"
        r"ser[aá]n? exigibles?|proceder[aá]n?)\b",
        _F,
    ),
    "exc_en_contrario": re.compile(
        r"\b(pacto|convenio|disposici[oó]n|acuerdo) en contrario\b|\bsalvedad\b|\bsalvo que\b", _F
    ),
    # requirement / condition markers
    "req_siempre": re.compile(r"\bsiempre (que|y cuando)\b|\ba condici[oó]n de\b|\bcon tal de que\b", _F),
    "req_requisito": re.compile(
        r"\brequisitos?\b|\bse requiere\w*|\brequerir[aá]n?\b|\bes (necesario|indispensable|requisito)\b|"
        r"\bser[aá] (necesario|indispensable)\b|\bdeber[aá]n? (acreditar|cumplir|contar|presentar|exhibir)\b|"
        r"\b(cumpl\w+|contar|cuente\w*|acredit\w+) con\b",
        _F,
    ),
    "req_solo": re.compile(
        r"\b(s[oó]lo|solamente|[uú]nicamente) (cuando|si|en (el|los) caso|en caso|con)\b|\bsolo si\b", _F
    ),
    "req_opener": re.compile(
        _START + r"(cuando|si|en caso de|tratándose de|de (ser|no|existir|haber)|una vez que|previo|para (que )?\w+)\b",
        _F,
    ),
    "req_para_deber": re.compile(
        r"\bpara\b[^.;:]{0,120}\b(deber[aá]n?|debe|deben|se requiere|ser[aá] necesario|es necesario)\b", _F
    ),
    # duty / permission markers
    "duty": re.compile(
        r"\b(deber[aá]n?|debe|deben|debiendo|est[aá]n? obligad[oa]s?|tiene(n)? (la )?obligaci[oó]n|tendr[aá]n? que|"
        r"es obligatorio|ser[aá] obligatori\w+|obligad[oa]s? a)\b",
        _F,
    ),
    "prohibition": re.compile(
        r"\b(no (podr[aá]n?|deber[aá]n?|se permite|est[aá] permitido)|queda(n)? prohibid\w+|se proh[ií]be|prohibid[oa]s?)\b",
        _F,
    ),
    "permission": re.compile(
        r"\b(podr[aá]n?|puede|pueden|tiene(n)? derecho|est[aá]n? facultad\w+|facultad\w*|se compromet\w+)\b", _F
    ),
    "future": re.compile(r"\b(?!(?:est|ser|habr|ten|ma[nñ]|ya|ac|all|aqu|all[ií])\b)\w{3,}(r[aá]n?)\b", _F),
    # process-step markers
    "step_verb_start": re.compile(
        _START
        + r"(?!(?:"
        + _NOT_VERB
        + r")\b)[a-záéíóúñ]{4,}(a|e|an|en)\s+(el|la|los|las|un|una|al|a|en|de|su|sus|lo|le|se|que|y|del|por|dicha|los|copia|oficio)\b",
        _F,
    ),
    "step_infinitive_start": re.compile(_START + r"(?!(?:" + _NOT_VERB + r")\b)[a-záéíóúñ]{4,}(ar|er|ir)\s+\w+", _F),
    "step_se_present": re.compile(
        r"\bse (env[ií]a|turna|registra|elabora|genera|recibe|captura|integra|remite|entrega|emite|revisa|verifica|solicita|asigna|notifica|archiva|firma|realiza|elaboran?|remiten|envían|turnan|registran|reciben)\b",
        _F,
    ),
    "step_sequence": re.compile(
        r"\b(posteriormente|a continuaci[oó]n|despu[eé]s de|finalmente|enseguida|primeramente|una vez (que )?\w+|y (turna|registra|env[ií]a|solicita|elabora|genera|remite|entrega|notifica|archiva|firma)\b)",
        _F,
    ),
}
FLAG_NAMES = list(FLAGS)
N_FLAGS = len(FLAG_NAMES)


def lexical_features(texts: list[str]) -> np.ndarray:
    """Binary float32 matrix (len(texts), N_FLAGS)."""
    out = np.zeros((len(texts), N_FLAGS), dtype=np.float32)
    for i, text in enumerate(texts):
        flat = " ".join(text.split())
        for j, pattern in enumerate(FLAGS.values()):
            if pattern.search(flat):
                out[i, j] = 1.0
    return out
