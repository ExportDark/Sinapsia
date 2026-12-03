"""Day 3: final report of the network on the extended dataset -> reports/day3/RESULTS.md.

Usage (from backend/):  python scripts/day3_report.py   (after train_nn.py cv/select and build_classifier.py)
Reads selection_ext.json, cv_results_ext*.json, threshold.json, the first-round results (cv_results_[abc].json,
lexical_attention.json), the audit and the datasets. Evaluates trained_models/classifier_v1.pt on the test sets
with the stored e5 embeddings (the labels there are Claude's: the hand review is still pending)."""

from __future__ import annotations

import json
import sys
import warnings
from collections import Counter
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))
sys.path.insert(0, str(Path(__file__).resolve().parent))
warnings.filterwarnings("ignore")

import numpy as np  # noqa: E402
import torch  # noqa: E402
import train_nn as tn  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.services.ai.neural_network import mlp  # noqa: E402
from app.services.ai.neural_network.classifier import SentenceClassifier  # noqa: E402
from app.services.ai.neural_network.data import CLASSES, is_real, load_splits  # noqa: E402
from app.services.ai.neural_network.metrics import summarize  # noqa: E402

FIRST_ROUND_BEST = "logreg_lex_syn1.0"  # the 0.637 and 0.48 the owner asked to compare against


def table(header: list[str], rows: list[list]) -> list[str]:
    return [
        "| " + " | ".join(header) + " |",
        "|" + "---|" * len(header),
        *["| " + " | ".join(str(c) for c in row) + " |" for row in rows],
        "",
    ]


def first_round(reports: Path) -> dict:
    for name in ("cv_results_a.json", "cv_results_b.json", "cv_results_c.json"):
        data = json.loads((reports / name).read_text(encoding="utf-8"))
        if FIRST_ROUND_BEST in data:
            r = data[FIRST_ROUND_BEST]
            return {
                "lodo": r["lodo_macro_f1"][0],
                "cv": r["cv_macro_f1"][0],
                "recall_condition": r["recall"]["CONDITION"],
            }
    raise SystemExit("no first-round results found")


def audit_counts(path: Path) -> tuple[Counter, Counter]:
    pairs, net = Counter(), Counter()
    for line in path.read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        pairs[(r["old"], r["new"])] += 1
        net[r["old"]] -= 1
        net[r["new"]] += 1
    return pairs, net


def evaluate_on_tests(classifier: SentenceClassifier, splits: dict) -> dict:
    out = {}
    for name in ("test_in", "test_out"):
        split = splits[name]
        x = (torch.from_numpy(tn.features(split)),)
        probs = np.mean([mlp.predict_proba(m, x) for m in classifier.models], axis=0)
        s = summarize(split.y, probs.argmax(1))
        out[name] = {
            "n": len(split),
            "macro_f1_present": s["macro_f1_present"],
            "accuracy": s["accuracy"],
            "per_class": s["per_class"],
        }
    return out


def attention_note(reports: Path) -> list[str]:
    data = json.loads((reports / "lexical_attention.json").read_text(encoding="utf-8"))
    best_attention = data["best_attention"]
    tops, uniform = [], []
    for items in data["examples"].values():
        for ex in items:
            tops.append(ex["words"][0][1])
            uniform.append(1 / max(len(ex["text"].split()), 1))
    return [
        f"La mejor cabeza con atención (`{best_attention}`) quedó en el último lugar entre las redes con banderas "
        "(F1 macro CV 0.596 y 0.475 con dominio excluido en la primera ronda, contra 0.714 y 0.609 del MLP). "
        f"Sus pesos son casi uniformes: la palabra más atendida recibe en promedio {np.mean(tops):.3f} de los pesos, "
        f"contra {np.mean(uniform):.3f} que le tocaría con pesos iguales ({len(tops)} ejemplos de EXCEPTION y CONDITION). "
        "La explicación probable es que los estados por token de e5 ya llevan el contexto de toda la oración, así que "
        "promediarlos con pesos iguales pierde poco y aprender pesos no aporta. Es un resultado negativo: no se usa."
    ]


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    settings = get_settings()
    reports = settings.reports_dir / "day3"
    sel = json.loads((reports / tn.SELECTION).read_text(encoding="utf-8"))
    thr = json.loads((reports / "threshold.json").read_text(encoding="utf-8"))
    old = first_round(reports)
    ens, base = sel["ensemble"], sel["baseline_metrics"]
    splits = load_splits()
    train = splits["train"]
    classifier = SentenceClassifier.load()
    tests = evaluate_on_tests(classifier, splits)
    pairs, net = audit_counts(settings.data_dir / "labels" / "audit_day3.jsonl")
    real = is_real(train.rows)
    by_domain = Counter(r["domain"] for r, k in zip(train.rows, real, strict=True) if k)
    by_class = Counter(r["label"] for r, k in zip(train.rows, real, strict=True) if k)
    chosen = thr["chosen"]
    meta = classifier.metadata

    md = ["# Resultados del día 3: red neuronal sobre el dataset ampliado", ""]
    md += [
        f"Clasificador del sistema: **ensamble de {len(meta['seeds'])} semillas de `{sel['winner']}`** "
        f"(MLP 401→256→128→5 sobre e5 + 17 banderas léxicas, sintéticos con peso {meta['config']['syn_weight']}, "
        f"{meta['epochs']} épocas), guardado en `trained_models/classifier_v1.pt`. "
        f"Dataset: {sum(by_domain.values())} oraciones reales de {len(by_domain)} dominios "
        f"({', '.join(f'{d} {n}' for d, n in sorted(by_domain.items()))}), "
        f"clases reales {dict(by_class)}.",
        "",
        "## Resumen frente a la primera ronda",
        "",
    ]
    lr1 = next(r for r in sel["table"] if r["name"] == "logreg_lex_syn1.0")
    md += table(
        [
            "medida",
            "primera ronda (LR + banderas, 4 dominios)",
            "ensamble final",
            "LR + banderas, peso 0 (elegido por empate)",
            "LR + banderas, peso 1",
        ],
        [
            [
                "F1 macro, validación cruzada",
                f"{old['cv']:.3f}",
                f"{ens['cv']['macro_f1']:.3f}",
                f"{base['cv_macro_f1'][0]:.3f}",
                f"{lr1['cv']:.3f}",
            ],
            [
                "F1 macro con dominio excluido, 4 dominios originales",
                f"{old['lodo']:.3f}",
                f"{ens['lodo4_macro_f1']:.3f}",
                f"{base['lodo4_macro_f1'][0]:.3f}",
                f"{lr1['lodo4']:.3f}",
            ],
            [
                "F1 macro con dominio excluido, 5 dominios",
                "-",
                f"{ens['lodo_macro_f1']:.3f}",
                f"{base['lodo_macro_f1'][0]:.3f}",
                f"{lr1['lodo']:.3f}",
            ],
            [
                "recall de CONDITION (validación cruzada)",
                f"{old['recall_condition']:.2f}",
                f"{ens['cv']['per_class']['CONDITION']['recall']:.2f}",
                f"{base['recall']['CONDITION']:.2f}",
                f"{lr1['recall_condition']:.2f}",
            ],
            [
                "puntaje de selección (CV y dominio excluido de 5)",
                "-",
                f"{ens['score']:.3f}",
                f"{base['score']:.3f}",
                f"{lr1['score']:.3f}",
            ],
        ],
    )
    md += [
        f"Con una semilla, la red elegida queda a {abs(sel['difference_vs_baseline']):.3f} de LR + banderas (peso 0) en el puntaje de "
        f"selección ({'por debajo' if sel['difference_vs_baseline'] < 0 else 'por encima'}); el ensamble de 3 semillas llega a "
        f"{ens['score']:.3f}. Contra LR con peso 1, que tiene el puntaje más alto de todas las configuraciones ({lr1['score']:.3f}), "
        f"la diferencia es de {ens['score'] - lr1['score']:+.3f}. Todo cae dentro del margen de 0.02 que fijó el dueño; "
        "la red es el clasificador de todos modos (regla 0 de DECISIONS §3).",
        "",
        "**Lectura honesta.** Ampliar el dataset no subió el F1 con dominio excluido en los 4 dominios originales "
        f"({ens['lodo4_macro_f1']:.3f} contra {old['lodo']:.3f}): el número cambia de dataset, de cabeza (red en lugar de LR) y de "
        "semillas a la vez, y `standards` (dominio nuevo) es el más difícil de predecir sin haberlo visto. "
        f"El recall de CONDITION sube de {old['recall_condition']:.2f} a {ens['cv']['per_class']['CONDITION']['recall']:.2f}, "
        "poco. Ni Wide & Deep ni el MLP regularizado superan al MLP de la primera ronda.",
        "",
        "## F1 macro con dominio excluido por dominio (ensamble)",
        "",
    ]
    md += table(
        ["dominio excluido", "oraciones", "F1 macro"],
        [[d, v["n"], f"{v['macro_f1']:.3f}"] for d, v in ens["lodo"].items()],
    )
    md += ["## Por clase (validación cruzada, ensamble)", ""]
    md += table(
        ["clase", "precisión", "recall", "F1", "soporte"],
        [
            [c, f"{v['precision']:.2f}", f"{v['recall']:.2f}", f"{v['f1']:.2f}", v["support"]]
            for c, v in ens["cv"]["per_class"].items()
        ],
    )
    md += ["## Búsqueda (3 semillas, 5 pliegues y dominio excluido; ordenada por puntaje)", ""]
    md += table(
        [
            "configuración",
            "peso sintéticos",
            "F1 CV",
            "F1 dominio excl. (5)",
            "F1 dominio excl. (4)",
            "puntaje",
            "recall CONDITION",
            "peso elegido",
        ],
        [
            [
                r["name"],
                r["syn_weight"],
                f"{r['cv']:.3f}",
                f"{r['lodo']:.3f}",
                f"{r['lodo4']:.3f}",
                f"{r['score']:.3f}",
                f"{r['recall_condition']:.2f}",
                "sí" if r["chosen_weight"] else "",
            ]
            for r in sel["table"]
        ],
    )
    md += [
        "Puntaje = promedio del F1 macro de validación cruzada y del F1 macro con dominio excluido (5 dominios). "
        f"Peso de los sintéticos: el menor cuyo puntaje queda a ≤ {tn.TIE} del mejor de su arquitectura. "
        f"Pesos elegidos: {sel['weights']}.",
        "",
        "## Auditoría de etiquetas (aclaración 12 y 5 cambios del dueño)",
        "",
    ]
    md += table(["de", "a", "oraciones"], [[o, n, c] for (o, n), c in sorted(pairs.items())])
    md += [
        f"Cambio neto por clase: {dict(net)}. Los nodos de decisión de un flujo se etiquetan CONDITION desde el etiquetado "
        "del lote nuevo (aclaración 12). Los archivos de Claude no se reescriben: la auditoría se aplica al construir el dataset.",
        "",
        "## Filtro por fragmento",
        "",
        "Un fragmento va a Gemini si al menos una oración no es ruido ni OTHER con p ≥ umbral; se omite solo si todas lo son. "
        "El umbral parte de 0.8 y sube de 0.05 en 0.05 hasta que la fuga sea ≤ 2 %. Fuga = fragmentos con una oración útil "
        "etiquetada que se omitirían, entre los fragmentos con alguna.",
        "",
    ]
    md += table(
        ["umbral", "fuga", "fragmentos con oración útil perdidos", "fragmentos omitidos", "% omitido"],
        [
            [
                f"{t['threshold']:.2f}",
                f"{100 * t['leakage']:.2f} %",
                f"{t['lost']}/{t['chunks_with_useful']}",
                f"{t['skipped']}/{t['chunks']}",
                f"{100 * t['saved']:.1f} %",
            ]
            for t in thr["tried"]
        ],
    )
    md += [
        f"Umbral elegido: **{chosen['threshold']:.2f}**. Las oraciones etiquetadas usan la probabilidad fuera de muestra del ensamble; "
        "las demás, la del modelo final (no las vio). Con `ingest_corpus.py --classify` sobre todos los documentos se omite "
        "10.8 % de los fragmentos, pero en los de entrenamiento el modelo final ya vio sus oraciones etiquetadas: las cifras "
        "honestas son las de los documentos de prueba (TecNM cap. 12: 0 % omitido; SAT, fuera de dominio: ≈ 2 %). "
        "El ahorro es modesto porque casi todo fragmento mezcla alguna oración útil.",
        "",
        "## Pruebas (etiquetas de Claude; la revisión humana a ciegas sigue pendiente)",
        "",
    ]
    md += table(
        ["prueba", "oraciones", "F1 macro (clases presentes)", "exactitud"] + [f"recall {c}" for c in CLASSES],
        [
            [name, t["n"], f"{t['macro_f1_present']:.3f}", f"{t['accuracy']:.3f}"]
            + [f"{t['per_class'][c]['recall']:.2f}" if t["per_class"][c]["support"] else "-" for c in CLASSES]
            for name, t in tests.items()
        ],
    )
    md += ["## Atención sobre tokens (resultado negativo)", "", *attention_note(reports), ""]
    md += [
        "## Sintéticos",
        "",
        "Un clasificador sencillo separa oraciones reales de sintéticas con AUC ≈ 0.99 (primera ronda, "
        "`lexical_attention.md`): son fáciles de reconocer y no se confunden con texto real. Peso elegido por el criterio "
        "del dueño (puntaje; empate a ≤ 0.01 → el menor): MLP 1.0; LR + banderas 0 (sus tres pesos quedan a 0.008). "
        "El MLP regularizado sin sintéticos (peso 0) se desploma (puntaje 0.56 contra 0.65 con peso 1): sin los sintéticos "
        "de EXCEPTION y CONDITION esa red pequeña no aprende esas clases dentro de la paciencia del entrenamiento.",
        "",
        "## Metas de DECISIONS §12",
        "",
        f"- F1 macro ≥ 0.75 en dominio: **no se cumple** (validación cruzada {ens['cv']['macro_f1']:.3f}; prueba en dominio "
        f"{tests['test_in']['macro_f1_present']:.3f} con etiquetas de Claude).",
        f"- Fuera de dominio no más de ~10 puntos abajo: **no se cumple** (prueba SAT {tests['test_out']['macro_f1_present']:.3f}, "
        f"{100 * (tests['test_in']['macro_f1_present'] - tests['test_out']['macro_f1_present']):.0f} puntos por debajo de la prueba en dominio). "
        "En SAT, EXCEPTION y RULE son las clases que más se pierden; la revisión humana dirá cuánto de esto es del modelo y "
        "cuánto de las etiquetas de Claude.",
        "",
        "## Advertencias",
        "",
        "- Las banderas léxicas reproducen parte del criterio con que Claude etiquetó (palabras como «salvo», «siempre que»). "
        "Por eso el F1 en validación cruzada sobre etiquetas de Claude sobrestima: la medida independiente es la prueba "
        "revisada a mano (0 de 180 etiquetas revisadas hasta hoy) y la referencia de Gemini Flash (pendiente).",
        "- Los pliegues sin fuga (casi duplicados con coseno ≥ 0.95) quedan desbalanceados: un grupo de 1,158 oraciones "
        "(34 % de las reales, encadenado entre leyes, NOM y reglamentos UNAM) cae entero en el pliegue 0 (1,271 oraciones; "
        "los otros, ≈ 530). Subir el umbral de casi duplicado a 0.96 equilibra los pliegues pero deja fuga (2.3 % de las "
        "filas con vecino en otro pliegue; 5.5 % con 0.97): se mantuvo 0.95.",
        "- Hipótesis sin probar sobre por qué las redes no superan a LR: los 384 valores de e5 normalizado son pequeños frente a "
        "las banderas 0/1 y la red aprende lento; escalar la entrada (por ejemplo × √384) o estandarizar podría ayudar. "
        "No se corrió porque queda fuera de la lista de candidatos acordada.",
        f"- El filtro de OTHER por fragmento omite poco (≈ {100 * chosen['saved']:.0f} %): el ahorro de llamadas a Gemini es chico con este umbral.",
        "",
    ]
    out = reports / "RESULTS.md"
    out.write_text("\n".join(md) + "\n", encoding="utf-8", newline="\n")
    print(f"escrito {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
