"""Benchmark 2: figuras fáciles de leer para la memoria (SVG, solo librería estándar).

Uso (desde la raíz del repo, después de ``slm_juzgar``)::

    python -m modules.router.benchmark.grafico_slm

Escribe en ``docs/benchmarks/enrutador/02-slm-finalistas/``:

- ``qwen-por-limite.svg``: qué pasa con las preguntas de las guías según cuántos
  errores aceptemos (el umbral de Qwen que sale para cada límite).
- ``comparacion-slm.svg``: los 4 finalistas con el mismo límite de errores.
- ``sin-umbral.svg``: los 4 finalistas tal cual responden, sin filtrar por confianza.

Cada barra es 100 preguntas de las guías partidas en tres: las resuelve el SLM,
van al LLM o llega una respuesta mala al cliente. Se usa la condición "guía
correcta" en español, que mide solo al SLM. El umbral se elige con las preguntas
y las trampas juntas, como en ``slm_analizar``.
"""

import argparse
import statistics
from collections import defaultdict
from html import escape
from pathlib import Path

from modules.router.benchmark.slm_analizar import SIGNALS, best_coverage, clean_signals, curve, load, outcome
from modules.router.benchmark.slm_generar import FINALISTS, OUT_DIR

# Paleta de referencia (skill dataviz). El rojo es el color de estado "crítico": solo para errores.
SLM, LLM, ERR = "#257de0", "#c9c9c9", "#ec4647"
TEXT, TEXT_2, SURFACE = "#191919", "#666666", "#ffffff"
FONT = "font-family='Inter, Helvetica, Arial, sans-serif'"
LIMITS = (0.0, 0.01, 0.03, 0.05)


def text(x, y, s, size=12, color=TEXT, anchor="start", weight=400):
    return (f"<text x='{x:.1f}' y='{y:.1f}' {FONT} font-size='{size}' fill='{color}' "
            f"text-anchor='{anchor}' font-weight='{weight}'>{escape(s)}</text>")


def load_results(d: Path) -> list[dict]:
    answers = [clean_signals(r) for r in load(d / "respuestas.jsonl") if "error" not in r]
    grades = defaultdict(list)
    for j in load(d / "juicios.jsonl"):
        if j.get("nota") is not None:
            grades[(j["modelo"], j["id"], j["condicion"])].append(j["nota"])
    for r in answers:
        g = grades.get((r["modelo"], r["id"], r["condicion"]))
        r["nota"] = statistics.median(g) if g else None
        r["resultado"] = outcome(r, r["nota"])
    return answers


def split(rows: list[dict], signal: str, threshold: float) -> dict:
    """Reparto de las preguntas de las guías y de las trampas con un umbral."""
    kept = lambda r: r["resultado"] in ("bien", "mal") and (r[signal] if r[signal] is not None else 0) >= threshold
    faq = [r for r in rows if r["intencion"] == "faq"]
    traps = [r for r in rows if r["intencion"] != "faq"]
    return {
        "slm": sum(kept(r) and r["resultado"] == "bien" for r in faq) / len(faq),
        "err": sum(kept(r) and r["resultado"] == "mal" for r in faq) / len(faq),
        "errores": sum(kept(r) and r["resultado"] == "mal" for r in faq),
        "preguntas": len(faq),
        "llm": sum(not kept(r) for r in faq) / len(faq),
        "trampas_inventadas": sum(kept(r) for r in traps),
        "trampas": len(traps),
    }


def best_setting(rows: list[dict], limit: float) -> tuple[str, float] | None:
    """La señal y el umbral que más resuelven sin pasar del límite de errores."""
    best = None
    for s in SIGNALS:
        bc = best_coverage(curve(rows, s), limit)
        if bc and (best is None or bc[1] > best[2]):
            best = (s, bc[0], bc[1])
    return (best[0], best[1]) if best else None


def stacked_bar(x, y, w, h, parts) -> list[str]:
    """Barra partida en bloques con 2 px de separación; cada bloque lleva su %."""
    el, cx = [], x
    shown = [(v, c, label) for v, c, label in parts if v > 0]
    for i, (v, color, label) in enumerate(shown):
        bw = v * w - (2 if i < len(shown) - 1 else 0)
        el.append(f"<rect x='{cx:.1f}' y='{y}' width='{max(bw, 1):.1f}' height='{h}' rx='4' fill='{color}'>"
                  f"<title>{escape(label)}: {v * 100:.0f} %</title></rect>")
        if bw > 34:
            ink = TEXT if color == LLM else SURFACE
            el.append(text(cx + bw / 2, y + h / 2 + 4, f"{v * 100:.0f} %", 12, ink, "middle", 600))
        cx += v * w
    return el


def right_text(p: dict) -> str:
    errors = f"{p['errores']} {'error' if p['errores'] == 1 else 'errores'} de {p['preguntas']}"
    return f"{errors} · trampas inventadas: {p['trampas_inventadas']}/{p['trampas']}"


def legend(x, y) -> list[str]:
    el = []
    for i, (c, label) in enumerate(((SLM, "Las resuelve el SLM (gratis)"), (LLM, "Van al LLM (de pago)"),
                                    (ERR, "Respuesta mala al cliente"))):
        lx = x + i * 215
        el += [f"<rect x='{lx}' y='{y - 10}' width='12' height='12' rx='3' fill='{c}'/>", text(lx + 18, y, label, 12)]
    return el


def figure(title, subtitle, rows_spec, path: Path, note: str) -> None:
    """rows_spec: [(etiqueta, subetiqueta, reparto, texto a la derecha)]."""
    W, ox, w, bar_h, gap = 920, 190, 470, 30, 26
    H = 130 + len(rows_spec) * (bar_h + gap) + 40
    el = [f"<rect width='{W}' height='{H}' fill='{SURFACE}'/>",
          text(24, 36, title, 16, weight=600), text(24, 58, subtitle, 12, TEXT_2)]
    el += legend(24, 90)
    y = 120
    for label, sub, parts, right in rows_spec:
        el.append(text(ox - 12, y + 13, label, 13, TEXT, "end", 600))
        if sub:
            el.append(text(ox - 12, y + 28, sub, 11, TEXT_2, "end"))
        el += stacked_bar(ox, y, w, bar_h, [(parts["slm"], SLM, "Resuelve el SLM"),
                                              (parts["llm"], LLM, "Al LLM"), (parts["err"], ERR, "Respuesta mala")])
        el.append(text(ox + w + 14, y + 19, right, 11, TEXT_2))
        y += bar_h + gap
    el.append(text(24, H - 16, note, 11, TEXT_2))
    path.write_text(f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 {W} {H}' width='{W}' height='{H}' "
                    f"role='img' aria-label='{escape(title)}'>" + "".join(el) + "</svg>\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dir", type=Path, default=OUT_DIR)
    parser.add_argument("--limite", type=float, default=0.01, help="errores aceptados en la comparación")
    args = parser.parse_args()

    answers = load_results(args.dir)
    # Guía correcta para las preguntas; las trampas solo existen con el RAG real.
    by_model = {m: [r for r in answers if r["modelo"] == m and r["idioma"] == "es" and
                    (r["condicion"] == "guia_correcta" or (r["condicion"] == "rag" and r["intencion"] != "faq"))]
                for m in FINALISTS}

    qwen = by_model["qwen3.5:4b"]
    rows = []
    for limit in LIMITS:
        s, t = best_setting(qwen, limit)
        p = split(qwen, s, t)
        rows.append((f"≤ {limit * 100:.0f} % de errores", f"umbral {t:.2f}".replace(".", ","), p,
                     right_text(p)))
    figure("¿Cuántos errores aceptamos? Qwen 3.5 4B",
           "De cada 100 preguntas de las guías: cuanto menos error aceptamos, más mensajes van al LLM.",
           rows, args.dir / "qwen-por-limite.svg",
           "Señal de confianza: verificación «¿tu respuesta está en los fragmentos? sí/no». 97 preguntas en español.")

    rows = []
    for m, rs in by_model.items():
        setting = best_setting(rs, args.limite)
        if not setting:
            continue
        s, t = setting
        p = split(rs, s, t)
        rows.append((m, SIGNALS[s].lower(), p, right_text(p)))
    rows.sort(key=lambda r: -r[2]["slm"])
    figure(f"Los 4 SLM con el mismo límite: ≤ {args.limite * 100:.0f} % de errores",
           "De cada 100 preguntas de las guías, cuántas resuelve cada SLM sin pasar ese límite.",
           rows, args.dir / "comparacion-slm.svg",
           "Cada SLM con la señal de confianza que mejor le funciona. 97 preguntas en español, con la guía correcta.")
    rows = []
    for m, rs in by_model.items():
        p = split(rs, "confianza_dicha", float("-inf"))  # sin umbral: se envía todo lo que responde
        rows.append((m, "", p, right_text(p)))
    rows.sort(key=lambda r: -r[2]["slm"])
    figure("Los 4 SLM sin umbral: tal cual responden",
           "De cada 100 preguntas de las guías: bien, se calla (va al LLM) o mal. Se envía todo lo que el SLM responde.",
           rows, args.dir / "sin-umbral.svg",
           "Sin filtrar por confianza. 97 preguntas en español, con la guía correcta. Las trampas inventadas también llegarían al cliente.")
    print(f"Listo: {args.dir}/qwen-por-limite.svg, comparacion-slm.svg y sin-umbral.svg")


if __name__ == "__main__":
    main()
