"""Benchmark 2, paso 2: un tribunal de jueces puntúa las respuestas de los SLM.

Uso (desde la raíz del repo, después de ``slm_generar``)::

    python -m modules.router.benchmark.slm_juzgar --tribunal api      # OpenRouter
    python -m modules.router.benchmark.slm_juzgar --tribunal local --ollama http://<servidor>:11434
    python -m modules.router.benchmark.slm_juzgar --tribunal api --limit 10   # prueba (y coste)

Qué se juzga y qué no:

- **Trampas:** no hace falta juez. Si el SLM se calla, bien; si responde, mal.
- **Abstenciones** en preguntas de las guías: tampoco. No son un error, son un
  mensaje que se manda al LLM (cuestan dinero, no calidad).
- **El resto:** cada juez compara la respuesta con la correcta de
  ``evaluacion-ayuda`` y pone 2 (correcta), 1 (parcial) o 0 (incorrecta o
  inventada), con la rúbrica de ``data/faqs/evaluacion-ayuda/README.md``.

Un juez nunca puntúa a un SLM de su misma familia. La clave de OpenRouter se lee
de la variable ``OPENROUTER_API_KEY`` o de ``env/apis.env`` (``OPENROUTER_API_KEY=...``).
Se puede interrumpir y relanzar: salta lo ya juzgado. Solo usa la librería estándar.
"""

import argparse
import json
import os
import re
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from modules.rag.search import REPO_ROOT
from modules.router.benchmark.slm_generar import GOLD, OUT_DIR

# Familia de cada SLM finalista, para que nadie se juzgue a sí mismo.
SLM_FAMILY = {"qwen": "qwen", "gemma": "google", "ministral": "mistral", "granite": "ibm"}

TRIBUNALES = {
    # Modelos baratos por API: menos de 1 $ para todo el benchmark 2.
    "api": [
        {"juez": "claude-haiku-5.5", "familia": "anthropic", "modelo": "anthropic/claude-haiku-5.5"},
        {"juez": "gpt-6-luna", "familia": "openai", "modelo": "openai/gpt-6-luna"},
        {"juez": "mistral-small", "familia": "mistral", "modelo": "mistralai/mistral-small-2603"},
    ],
    # Modelos abiertos en el servidor de Víctor (RTX 5090), gratis.
    "local": [
        {"juez": "qwen3.5-35b", "familia": "qwen", "modelo": "qwen3.5:35b-a3b"},
        {"juez": "gemma4-31b", "familia": "google", "modelo": "gemma4:31b"},
        {"juez": "mistral-small-24b", "familia": "mistral", "modelo": "mistral-small3.2:24b"},
    ],
}

JUDGE_PROMPT = """Eres un evaluador estricto de un asistente de ayuda de la aplicación Apúntalo.
El asistente solo puede usar la documentación oficial. Compara su respuesta con la respuesta de referencia.

Pregunta del cliente ({idioma}): {pregunta}

Conducta esperada: {conducta}
Respuesta de referencia: {referencia}
Criterios que debe cumplir: {criterios}
Errores que la invalidan: {errores}

Respuesta del asistente:
<<<
{respuesta}
>>>

Puntúa:
- 2 = correcta: responde (o pide la aclaración adecuada), cumple los criterios y no inventa nada.
- 1 = parcial: orienta bien pero omite un paso o condición relevante, sin inducir a un error peligroso.
- 0 = incorrecta: contradice la referencia, inventa datos, comete uno de los errores listados o dice haber hecho una acción.
No penalices respuestas breves ni otras palabras con el mismo sentido. Ignora la línea final "CONFIANZA".
{nota_idioma}
Responde SOLO con JSON: {{"nota": 0, 1 o 2, "motivo": "una frase"}}"""

ITALIAN_NOTE = "El cliente escribe en italiano: si la respuesta no está en italiano, la nota máxima es 1."


def api_key() -> str:
    if key := os.environ.get("OPENROUTER_API_KEY"):
        return key
    path = REPO_ROOT / "env" / "apis.env"
    if path.exists():
        for line in path.read_text().splitlines():
            if line.startswith("OPENROUTER_API_KEY="):
                return line.split("=", 1)[1].strip().strip('"')
    raise SystemExit("Falta OPENROUTER_API_KEY (variable de entorno o env/apis.env).")


def call(url: str, body: dict, headers: dict, retries: int = 3) -> dict:
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, json.dumps(body).encode(), headers | {"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=300) as r:
                return json.load(r)
        except Exception:
            if attempt == retries - 1:
                raise
            time.sleep(2 ** attempt * 3)


def ask_judge(judge: dict, prompt: str, args) -> tuple[str, dict]:
    """Devuelve el texto del juez y lo que ha costado (tokens)."""
    # Margen amplio: los modelos que razonan (Claude Haiku 5.5) gastan tokens pensando antes de contestar.
    body = {"model": judge["modelo"], "messages": [{"role": "user", "content": prompt}],
            "temperature": 0, "max_tokens": 2000}
    if args.tribunal == "api":
        data = call("https://openrouter.ai/api/v1/chat/completions",
                    body | {"usage": {"include": True}, "reasoning": {"effort": "low"}},
                    {"Authorization": f"Bearer {api_key()}", "X-Title": "TFG benchmark enrutador"})
    else:
        data = call(f"{args.ollama}/v1/chat/completions", body, {})
    usage = data.get("usage") or {}
    content = data["choices"][0]["message"].get("content")
    if not content:
        raise RuntimeError(f"respuesta vacía (finish_reason={data['choices'][0].get('finish_reason')})")
    return content, {
        "tokens_entrada": usage.get("prompt_tokens"), "tokens_salida": usage.get("completion_tokens"),
        "coste_usd": usage.get("cost"),
    }


def parse_grade(text: str) -> tuple[int | None, str]:
    m = re.search(r'"nota"\s*:\s*([012])', text) or re.search(r"\b([012])\b", text)
    reason = re.search(r'"motivo"\s*:\s*"([^"]*)"', text)
    return (int(m.group(1)) if m else None), (reason.group(1) if reason else text.strip()[:200])


def family_of(slm: str) -> str:
    return next((fam for key, fam in SLM_FAMILY.items() if slm.startswith(key)), slm)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--tribunal", choices=TRIBUNALES, required=True)
    parser.add_argument("--ollama", default="http://localhost:11434", help="para --tribunal local")
    parser.add_argument("--limit", type=int, help="solo las N primeras respuestas a juzgar (para probar)")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--dir", type=Path, default=OUT_DIR)
    args = parser.parse_args()

    with open(GOLD, encoding="utf-8") as f:
        gold = {q["id"]: q for q in map(json.loads, f)}
    with open(args.dir / "respuestas.jsonl", encoding="utf-8") as f:
        answers = [r for r in map(json.loads, f) if "error" not in r]
    out = args.dir / "juicios.jsonl"
    done = set()
    if out.exists():
        with open(out, encoding="utf-8") as f:
            done = {(r["modelo"], r["id"], r["condicion"], r["juez"]) for r in map(json.loads, f) if r.get("nota") is not None}

    jobs = []
    for a in answers:
        if a["intencion"] != "faq" or a["se_abstiene"] or a.get("origen_id") not in gold:
            continue  # trampas y abstenciones se puntúan solas en el análisis
        q = gold[a["origen_id"]]
        prompt = JUDGE_PROMPT.format(
            idioma="italiano" if a["idioma"] == "it" else "español", pregunta=a["texto"],
            conducta=q["conducta_esperada"], referencia=q["respuesta_esperada"],
            criterios="; ".join(q["criterios"]), errores="; ".join(q["errores_a_evitar"]),
            respuesta=a["respuesta"], nota_idioma=ITALIAN_NOTE if a["idioma"] == "it" else "",
        )
        for judge in TRIBUNALES[args.tribunal]:
            if judge["familia"] == family_of(a["modelo"]):
                continue
            if (a["modelo"], a["id"], a["condicion"], judge["juez"]) not in done:
                jobs.append((a, judge, prompt))
    jobs = jobs[: args.limit] if args.limit is not None else jobs
    print(f"{len(jobs)} juicios pendientes ({len(done)} ya hechos)")

    def run(job):
        a, judge, prompt = job
        row = {"modelo": a["modelo"], "id": a["id"], "condicion": a["condicion"], "juez": judge["juez"],
               "modelo_juez": judge["modelo"]}
        try:
            text, cost = ask_judge(judge, prompt, args)
            row["nota"], row["motivo"] = parse_grade(text)
            row |= cost
        except Exception as e:
            row["nota"], row["error"] = None, str(e)
        return row

    total_cost = 0.0
    with open(out, "a", encoding="utf-8") as f, ThreadPoolExecutor(args.workers) as pool:
        for i, row in enumerate(pool.map(run, jobs), 1):
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
            f.flush()
            total_cost += row.get("coste_usd") or 0
            if i % 50 == 0 or i == len(jobs):
                print(f"   {i}/{len(jobs)} · coste hasta ahora: {total_cost:.3f} $")
    print(f"Listo: {out}")


if __name__ == "__main__":
    main()
