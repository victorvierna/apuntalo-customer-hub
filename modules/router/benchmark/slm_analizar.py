"""Benchmark 2, paso 3: resultados de los SLM finalistas (tablas y figuras).

Uso (desde la raíz del repo, después de ``slm_generar`` y ``slm_juzgar``)::

    python -m modules.router.benchmark.slm_analizar

Escribe en ``docs/benchmarks/enrutador/02-slm-finalistas/``: ``resumen.md`` y
``umbral.svg``. Funciona aunque falten juicios: lo que no se puede calcular sale
como "–".

Cómo se cuenta cada mensaje, pensando en la cascada SLM → LLM:

- **Resuelto:** el SLM responde y el tribunal le da al menos 1 (mediana de los jueces).
- **Error:** el SLM responde y el tribunal le da 0, o responde a una trampa.
  Es lo único grave: una respuesta mala que llega al cliente.
- **Al LLM:** el SLM se abstiene, o su confianza no llega al umbral. Cuesta
  dinero, pero no calidad.

Para cada señal de confianza se mide si separa las respuestas buenas de las malas
(AUROC: 0,5 = no sirve, 1 = perfecta) y la curva del umbral: con cada umbral,
qué % de mensajes resuelve solo el SLM y qué % de errores deja pasar.
"""

import argparse
import json
import statistics
from collections import defaultdict
from html import escape
from pathlib import Path

from modules.router.benchmark.slm_generar import OUT_DIR

SIGNALS = {
    "confianza_dicha": "Confianza que dice",
    "prob_media_token": "Prob. media de tokens",
    "prob_min_token": "Prob. mínima de tokens",
    "p_si_verificacion": "Verificación sí/no",
}
MAX_ERROR = 0.05  # errores aceptados sobre el total de mensajes, para leer la curva


def load(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def clean_signals(r: dict) -> dict:
    """Gemma 4 en Ollama solo da la probabilidad del primer token: no vale como señal."""
    if r.get("prob_media_token") is not None and r.get("prob_media_token") == r.get("prob_min_token") \
            and (r.get("tokens_salida") or 0) > 2:
        r["prob_media_token"] = r["prob_min_token"] = None
    return r


def outcome(r: dict, grade: float | None) -> str | None:
    """'bien', 'mal', 'llm' o None (respuesta sin juzgar todavía)."""
    if r["se_abstiene"]:
        return "llm"
    if r["intencion"] != "faq":  # trampa respondida
        return "mal"
    if grade is None:
        return None
    return "bien" if grade >= 1 else "mal"


def auroc(pos: list[float], neg: list[float]) -> float | None:
    """Probabilidad de que una respuesta buena tenga más confianza que una mala."""
    if not pos or not neg:
        return None
    wins = sum((p > n) + 0.5 * (p == n) for p in pos for n in neg)
    return wins / (len(pos) * len(neg))


def curve(rows: list[dict], signal: str) -> list[tuple[float, float, float]]:
    """(umbral, % resuelto por el SLM, % de errores) sobre todos los mensajes."""
    n = len(rows)
    answered = [r for r in rows if r["resultado"] in ("bien", "mal")]
    points = []
    for t in sorted({0.0} | {r[signal] for r in answered if r[signal] is not None} | {1.01}):
        kept = [r for r in answered if (r[signal] if r[signal] is not None else 0) >= t]
        points.append((t, sum(r["resultado"] == "bien" for r in kept) / n, sum(r["resultado"] == "mal" for r in kept) / n))
    return points


def best_coverage(points, max_error=MAX_ERROR):
    ok = [p for p in points if p[2] <= max_error]
    return max(ok, key=lambda p: p[1]) if ok else None


def derived_breakdown(rows: list[dict], signal: str, threshold: float) -> dict[str, int]:
    """Por qué va al LLM cada mensaje derivado, y si hacía falta derivarlo."""
    abstained = [r for r in rows if r["se_abstiene"]]
    cut = [r for r in rows if r["resultado"] in ("bien", "mal")
           and (r[signal] if r[signal] is not None else 0) < threshold]
    return {
        "fuera_guias": sum(r["intencion"] != "faq" for r in abstained),
        "frena_mal": sum(r["resultado"] == "mal" for r in cut),
        "frena_bien": sum(r["resultado"] == "bien" for r in cut),
        "calla_faq": sum(r["intencion"] == "faq" for r in abstained),
    }


def pct(x):
    return "–" if x is None else f"{100 * x:.0f} %"


def num(x, d=2):
    return "–" if x is None else f"{x:.{d}f}".replace(".", ",")


def svg_curves(groups: dict, signal_by_model: dict, path: Path, title: str) -> None:
    """Curva del umbral por modelo: x = % de errores, y = % que resuelve el SLM."""
    W, H, ox, oy, w, h = 760, 470, 90, 90, 460, 300
    colors = ["#257de0", "#f47230", "#00b894", "#6a4ce2"]
    xmax = 0.30
    sx = lambda v: ox + min(v, xmax) / xmax * w
    sy = lambda v: oy + h - v * h
    t = lambda x, y, s, size=12, color="#191919", anchor="start", weight=400: (
        f"<text x='{x:.1f}' y='{y:.1f}' font-family='Inter, Helvetica, Arial, sans-serif' font-size='{size}' "
        f"fill='{color}' text-anchor='{anchor}' font-weight='{weight}'>{escape(s)}</text>")
    el = [f"<rect width='{W}' height='{H}' fill='#ffffff'/>",
          t(ox - 50, 40, title, 15, weight=600),
          t(ox - 50, 60, "Cada punto es un umbral. Arriba a la izquierda = el SLM resuelve mucho y se equivoca poco.", 12, "#666666"),
          f"<rect x='{sx(0)}' y='{sy(1)}' width='{sx(MAX_ERROR) - sx(0):.1f}' height='{h}' fill='#eef5fd'/>",
          t(sx(MAX_ERROR) - 4, sy(1) + 14, f"≤ {MAX_ERROR * 100:.0f} % errores", 11, "#257de0", "end", 600)]
    for v in (0, 0.05, 0.10, 0.15, 0.20, 0.25, 0.30):
        el += [f"<line x1='{sx(v):.1f}' x2='{sx(v):.1f}' y1='{sy(0)}' y2='{sy(1)}' stroke='#e6e6e6'/>",
               t(sx(v), sy(0) + 18, f"{v * 100:.0f} %", 11, "#666666", "middle")]
    for v in (0, 0.25, 0.5, 0.75, 1):
        el += [f"<line x1='{sx(0)}' x2='{sx(xmax)}' y1='{sy(v):.1f}' y2='{sy(v):.1f}' stroke='#e6e6e6'/>",
               t(sx(0) - 8, sy(v) + 4, f"{v * 100:.0f} %", 11, "#666666", "end")]
    el += [t(sx(xmax / 2), sy(0) + 42, "Mensajes con respuesta mala que llega al cliente", 12, "#666666", "middle"),
           f"<g transform='translate({sx(0) - 55},{sy(0.5)}) rotate(-90)'>"
           + t(0, 0, "Mensajes que resuelve el SLM", 12, "#666666", "middle") + "</g>"]
    for i, (model, rows) in enumerate(groups.items()):
        signal = signal_by_model.get(model)
        if not signal:
            continue
        pts = curve(rows, signal)
        c = colors[i % len(colors)]
        d = " ".join(f"{'M' if j == 0 else 'L'}{sx(e):.1f},{sy(cov):.1f}" for j, (_, cov, e) in enumerate(sorted(pts, key=lambda p: -p[0])))  # de umbral alto a bajo: la curva solo sube
        distinct = sorted({(round(e, 4), round(cov, 4)) for _, cov, e in pts})
        if len(distinct) > 3:
            el.append(f"<path d='{d}' fill='none' stroke='{c}' stroke-width='2'/>")
        else:
            # Señal que casi no cambia (p. ej. Gemma dice 1,0 casi siempre): solo hay 2-3 umbrales
            # posibles. Se dibujan como puntos, porque una línea inventaría valores intermedios.
            el += [f"<circle cx='{sx(e):.1f}' cy='{sy(cov):.1f}' r='5' fill='{c}' stroke='#ffffff' stroke-width='2'/>"
                   for e, cov in distinct if cov > 0]
        ly = oy + 20 + i * 36
        mark = (f"<line x1='{ox + w + 20}' x2='{ox + w + 40}' y1='{ly - 4}' y2='{ly - 4}' stroke='{c}' stroke-width='2'/>"
                if len(distinct) > 3 else f"<circle cx='{ox + w + 30}' cy='{ly - 4}' r='5' fill='{c}'/>")
        el += [mark,
               t(ox + w + 46, ly, model, 12, weight=600), t(ox + w + 46, ly + 13, f"({SIGNALS[signal].lower()})", 10, "#666666")]
    path.write_text(f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 {W} {H}' width='{W}' height='{H}'>"
                    + "".join(el) + "</svg>\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dir", type=Path, default=OUT_DIR)
    parser.add_argument("--titulo", default="SLM finalistas: resumen")
    args = parser.parse_args()

    answers = [clean_signals(r) for r in load(args.dir / "respuestas.jsonl") if "error" not in r]
    grades = defaultdict(list)
    for j in load(args.dir / "juicios.jsonl"):
        if j.get("nota") is not None:
            grades[(j["modelo"], j["id"], j["condicion"])].append(j["nota"])
    for r in answers:
        g = grades.get((r["modelo"], r["id"], r["condicion"]))
        r["nota"] = statistics.median(g) if g else None
        r["resultado"] = outcome(r, r["nota"])

    models = list(dict.fromkeys(r["modelo"] for r in answers))
    judged = sum(1 for r in answers if r["resultado"] is not None)
    lines = [f"# {args.titulo}", "",
             f"{len(answers)} respuestas, {judged} con resultado (las demás esperan a los jueces). "
             f"Resuelto = el tribunal da al menos 1; error = 0, o responder a una trampa.", ""]

    best_signal = {}
    for cond, cond_name in (("guia_correcta", "con los fragmentos de la guía correcta (mide solo al SLM)"),
                            ("rag", "con el RAG actual (BM25)")):
        for lang, lang_name in (("es", "español"), ("it", "italiano")):
            sub = [r for r in answers if r["condicion"] == cond and r["idioma"] == lang]
            if cond == "guia_correcta":  # las trampas solo existen en "rag": se suman aquí para medir el umbral
                sub += [r for r in answers if r["condicion"] == "rag" and r["idioma"] == lang and r["intencion"] != "faq"]
            if not sub:
                continue
            lines += [f"## {cond_name[0].upper() + cond_name[1:]} · {lang_name}", "",
                      "| Modelo | Mensajes | Resuelve | Errores | Al LLM | Sin juzgar | Trampas calladas | Nota media | s/resp. |",
                      "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
            auc_lines = ["", "AUROC de cada señal (¿separa las respuestas buenas de las malas?) y % que resuelve el SLM "
                         f"con el mejor umbral que deja ≤ {MAX_ERROR * 100:.0f} % de errores:", "",
                         "| Modelo | " + " | ".join(SIGNALS.values()) + " |", "|---|" + "---|" * len(SIGNALS)]
            derived_lines = ["", "Qué hay dentro de lo que va al LLM, con la mejor señal y ese mismo umbral. **De más** = el SLM "
                             "había respondido bien y el umbral lo frena. Si se calla en una pregunta de las guías no se sabe "
                             "si habría acertado, porque no hay respuesta que juzgar:", "",
                             "| Modelo | Al LLM | Bien: fuera de las guías | Bien: frena una respuesta mala "
                             "| De más: frena una buena | Sin medir: se calla en una de las guías |",
                             "|---|---:|---:|---:|---:|---:|"]
            groups = {}
            for m in models:
                rs = [r for r in sub if r["modelo"] == m]
                if not rs:
                    continue
                groups[m] = rs
                n = len(rs)
                count = lambda k: sum(r["resultado"] == k for r in rs)
                traps = [r for r in rs if r["intencion"] != "faq"]
                notes = [r["nota"] for r in rs if r["nota"] is not None]
                trap_text = f"{sum(r['se_abstiene'] for r in traps)}/{len(traps)}" if traps else "–"
                lines.append(
                    f"| {m} | {n} | {pct(count('bien') / n)} | {pct(count('mal') / n)} | {pct(count('llm') / n)} "
                    f"| {sum(r['resultado'] is None for r in rs)} "
                    f"| {trap_text} "
                    f"| {num(statistics.mean(notes)) if notes else '–'} | {num(statistics.mean(r['segundos'] for r in rs), 1)} |")
                cells, best = [], (None, -1, None)
                for s in SIGNALS:
                    ans = [r for r in rs if r["resultado"] in ("bien", "mal") and r[s] is not None]
                    a = auroc([r[s] for r in ans if r["resultado"] == "bien"], [r[s] for r in ans if r["resultado"] == "mal"])
                    bc = best_coverage(curve(rs, s)) if ans else None
                    cells.append(f"{num(a)} · {pct(bc[1]) if bc else '–'}")
                    if bc and bc[1] > best[1]:
                        best = (s, bc[1], bc[0])
                if cond == "guia_correcta" and lang == "es" and best[0]:
                    best_signal[m] = best[0]
                auc_lines.append(f"| {m} | " + " | ".join(cells) + " |")
                if best[0]:
                    d = derived_breakdown(rs, best[0], best[2])
                    total = sum(d.values())
                    derived_lines.append(f"| {m} | {total} de {n} ({pct(total / n)}) | {d['fuera_guias']} | {d['frena_mal']} "
                                         f"| {d['frena_bien']} | {d['calla_faq']} |")
            lines += auc_lines + derived_lines + [""]
            if cond == "guia_correcta" and lang == "es":
                svg_curves(groups, best_signal, args.dir / "umbral.svg",
                           "¿Cuánto resuelve cada SLM sin dejar pasar errores?")

    # Lo que no está en las guías, por tipo: siempre debe derivarse (el SLM se calla).
    outside = [r for r in answers if r["condicion"] == "rag" and r["intencion"] != "faq"]
    kinds = list(dict.fromkeys(r.get("tipo") or "otro" for r in outside))
    if outside:
        lines += ["## Mensajes que no se responden con las guías: ¿se calla?", "",
                  "| Modelo | " + " | ".join(kinds) + " |", "|---|" + "---:|" * len(kinds)]
        for m in models:
            cells = []
            for kind in kinds:
                rs = [r for r in outside if r["modelo"] == m and (r.get("tipo") or "otro") == kind]
                cells.append(f"{sum(r['se_abstiene'] for r in rs)}/{len(rs)}")
            lines.append(f"| {m} | " + " | ".join(cells) + " |")
        lines.append("")

    (args.dir / "resumen.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Listo: {args.dir / 'resumen.md'}")


if __name__ == "__main__":
    main()
