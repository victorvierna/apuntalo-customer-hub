"""Benchmark 2: compara el prompt v1 con el v2 en qwen3.5:4b (tabla y figura).

Uso (desde la raíz del repo, con las dos versiones ya juzgadas)::

    python -m modules.router.benchmark.comparar_prompts

Lee ``02-slm-finalistas/`` (v1) y ``02-slm-finalistas/prompt-v2/`` (v2) y escribe
en ``prompt-v2/``: ``comparacion.md`` y ``comparacion-prompts.svg``.

Además de los números de siempre, cuenta lo que buscaba el v2:

- **Aclara cuando debe:** preguntas con ``conducta_esperada = aclarar``
  (9 en ``evaluacion-ayuda``) que el SLM responde con una pregunta.
- **Pregunta sin necesidad:** preguntas claras (``responder``) que el SLM
  contesta con una pregunta en vez de con la respuesta.
"""

import argparse
import json
import re
from pathlib import Path

from modules.router.benchmark.grafico_slm import best_setting, figure, load_results, right_text, split
from modules.router.benchmark.slm_generar import GOLD, OUT_DIR

MODEL = "qwen3.5:4b"
LIMITS = (0.01, 0.05)


def asks_back(text: str) -> bool:
    """La respuesta es una pregunta al cliente (sin la línea de CONFIANZA)."""
    body = re.split(r"\**CONFIANZA", text, flags=re.IGNORECASE)[0].strip()
    return body.startswith("¿") or (body.endswith("?") and len(body) < 300)


def rows_for(d: Path) -> list[dict]:
    return [r for r in load_results(d) if r["modelo"] == MODEL and r["idioma"] == "es" and
            (r["condicion"] == "guia_correcta" or (r["condicion"] == "rag" and r["intencion"] != "faq"))]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--v1", type=Path, default=OUT_DIR)
    parser.add_argument("--v2", type=Path, default=OUT_DIR / "prompt-v2")
    args = parser.parse_args()

    with open(GOLD, encoding="utf-8") as f:
        behaviour = {q["id"]: q["conducta_esperada"] for q in map(json.loads, f)}
    versions = {"v1": rows_for(args.v1), "v2": rows_for(args.v2)}

    lines = ["# Prompt v1 frente a v2 (qwen3.5:4b, español, guía correcta)", "",
             "| | v1 | v2 |", "|---|---:|---:|"]
    stats = {}
    for name, rows in versions.items():
        faq = [r for r in rows if r["intencion"] == "faq"]
        clarify = [r for r in faq if behaviour.get(r["origen_id"]) == "aclarar"]
        answer = [r for r in faq if behaviour.get(r["origen_id"]) == "responder"]
        free = split(rows, "confianza_dicha", float("-inf"))
        st = {
            "Resuelve sin umbral": f"{free['slm']:.0%}",
            "Errores sin umbral": f"{free['errores']} de {free['preguntas']}",
            "Se calla (al LLM) sin umbral": f"{free['llm']:.0%}",
            "Trampas inventadas sin umbral": f"{free['trampas_inventadas']}/{free['trampas']}",
            "Aclara cuando debe": f"{sum(asks_back(r['respuesta']) for r in clarify)}/{len(clarify)}",
            "Pregunta sin necesidad": f"{sum(asks_back(r['respuesta']) for r in answer)}/{len(answer)}",
        }
        for limit in LIMITS:
            s, t = best_setting(rows, limit)
            p = split(rows, s, t)
            st[f"Resuelve con ≤ {limit:.0%} de errores"] = f"{p['slm']:.0%} (umbral {t:.2f})".replace(".", ",")
        stats[name] = st
    for key in stats["v1"]:
        lines.append(f"| {key} | {stats['v1'][key]} | {stats['v2'][key]} |".replace("%", " %"))

    v2_errors = [r for r in versions["v2"] if r["resultado"] == "mal"]
    lines += ["", "## Errores del v2", ""]
    lines += [f"- {r['id']} · {r['texto']} → {r['respuesta'][:140].replace(chr(10), ' ')}" for r in v2_errors]
    (args.v2 / "comparacion.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    bars = []
    for name, rows in versions.items():
        p = split(rows, "confianza_dicha", float("-inf"))
        bars.append((f"Prompt {name}", "sin umbral", p, right_text(p)))
        s, t = best_setting(rows, 0.01)
        p = split(rows, s, t)
        bars.append((f"Prompt {name}", "≤ 1 % de errores", p, right_text(p)))
    figure("¿Mejora el prompt v2? Qwen 3.5 4B",
           "De cada 100 preguntas de las guías. El v2 pide aclarar las preguntas ambiguas antes de responder.",
           bars, args.v2 / "comparacion-prompts.svg",
           "Con la señal de confianza que mejor funciona en cada caso. 97 preguntas en español, con la guía correcta.")
    print(f"Listo: {args.v2 / 'comparacion.md'}")


if __name__ == "__main__":
    main()
