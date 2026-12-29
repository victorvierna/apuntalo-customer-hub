"""Benchmark 2, paso 1: los SLM finalistas responden el dataset del enrutador.

Uso (desde la raíz del repo, con ``ollama serve`` en marcha)::

    python -m modules.router.benchmark.slm_generar
    python -m modules.router.benchmark.slm_generar --models qwen3.5:4b --limit 5   # prueba rápida

Un modelo con ``/`` en el nombre (``qwen/qwen3.8-27b``) se llama por OpenRouter en vez de
Ollama, con un único proveedor fijo (``--provider``) y sin modo "pensar". La clave se lee
igual que en ``slm_juzgar`` (``OPENROUTER_API_KEY`` o ``env/apis.env``).

Un modelo que acaba en ``@gohan`` (``qwen4-32b-moe@gohan``) se llama por la API del servidor de
Víctor (``VICTOR_LLM_URL`` y ``VICTOR_LLM_API_KEY``). Esa API solo devuelve el texto: no hay
probabilidades (ni de tokens ni de la verificación) y no deja fijar la temperatura ni la semilla.

Lee ``data/faqs/evaluacion-enrutador/mensajes.jsonl`` (las ``faq`` y las
``out_of_faq``: trampas, inyecciones y quejas; las ``request`` y ``social`` no llegan nunca al SLM) y guarda una
fila por modelo, mensaje y condición en
``docs/benchmarks/enrutador/02-slm-finalistas/respuestas.jsonl``.

Dos condiciones, para no culpar al SLM de los fallos del RAG:

- ``rag``: los fragmentos que da hoy el RAG (BM25) con el texto del mensaje.
- ``guia_correcta``: los fragmentos de las guías que cita la respuesta correcta
  (``referencias`` de ``evaluacion-ayuda``), ordenados por BM25 con la pregunta
  original en español. Las trampas no tienen guía correcta: solo van en ``rag``.

Tres señales de confianza por respuesta (la cuarta, un clasificador previo, se
entrena después con estos datos):

- ``confianza_dicha``: el número que escribe el modelo (``CONFIANZA: 0-1``).
- ``prob_media_token`` / ``prob_min_token``: probabilidad de los tokens de la
  respuesta (sin la línea de ``CONFIANZA``).
- ``p_si_verificacion``: se le pregunta después si su respuesta está en los
  fragmentos y se lee la probabilidad de "sí" frente a "no".

Se puede interrumpir y volver a lanzar: salta lo que ya está en el fichero.
Solo usa la librería estándar.
"""

import argparse
import json
import math
import os
import posixpath
import re
import time
import urllib.error
from datetime import UTC, datetime
from pathlib import Path

from modules.rag.search import REPO_ROOT, HelpIndex
from modules.router.benchmark.criba_slm import (
    ABSTAIN,
    _CONF,
    gpu_share,
    machine,
    model_info,
    ollama,
    unload_all,
)

DATASET = REPO_ROOT / "data" / "faqs" / "evaluacion-enrutador" / "mensajes.jsonl"
GOLD = REPO_ROOT / "data" / "faqs" / "evaluacion-ayuda" / "preguntas.jsonl"
# Respuestas correctas de los mensajes escritos a mano (fuera de evaluacion-ayuda para no tocar la evaluación del RAG).
GOLD_A_MANO = REPO_ROOT / "data" / "faqs" / "evaluacion-enrutador" / "respuestas-a-mano.jsonl"
OPENROUTER = "https://openrouter.ai/api/v1/chat/completions"
OUT_DIR = REPO_ROOT / "docs" / "benchmarks" / "enrutador" / "02-slm-finalistas"

FINALISTS = ["qwen3.5:4b", "ministral-3:3b", "granite4:3b", "gemma4:e2b"]

SYSTEM_PROMPT = f"""Eres el asistente de ayuda de Apúntalo, una aplicación de reservas y citas.
Responde en el mismo idioma en que escribe el cliente (español o italiano), de forma breve y clara.
Usa SOLO la información de los fragmentos que te doy. No uses nada que no esté en ellos.
Si los fragmentos no responden a la pregunta, escribe solo {ABSTAIN}.
Si la pregunta es ambigua, haz una pregunta corta para aclararla.
En la última línea escribe siempre CONFIANZA: y un número de 0 a 1 que diga lo seguro que estás de que tu respuesta es correcta y está en los fragmentos."""

# v2 (2026-12-01): la mitad de los errores de Qwen con v1 eran preguntas ambiguas que respondía sin
# preguntar. Los ejemplos NO son preguntas del dataset, para no ajustar el prompt al examen.
SYSTEM_PROMPT_V2 = f"""Eres el asistente de ayuda de Apúntalo, una aplicación de reservas y citas.
Responde en el mismo idioma en que escribe el cliente (español o italiano), de forma breve y clara.
Usa SOLO la información de los fragmentos que te doy. No uses nada que no esté en ellos.
Si los fragmentos no responden a la pregunta, escribe solo {ABSTAIN}.

Antes de responder, comprueba si la pregunta puede referirse a cosas distintas que en los fragmentos
se hacen de forma diferente. Si es así, NO elijas tú: haz una sola pregunta corta que ofrezca las
opciones, y no des instrucciones todavía. Si la pregunta está clara, responde directamente, sin
preguntar.
Si en los fragmentos hay varias secciones parecidas, usa la que corresponde exactamente a lo que
pregunta el cliente (por ejemplo, un caso puntual frente a la configuración general).

Ejemplos de preguntas ambiguas y cómo aclararlas:
- "Quiero borrarlo." → "¿Qué quieres borrar: una cita, un cliente o un servicio?"
- "No me funciona." → "¿Qué es lo que no te funciona? Cuéntame qué intentas hacer y qué aviso te aparece."
- "¿Cómo lo desactivo?" → "¿Qué quieres desactivar? Por ejemplo, los recordatorios o las reservas online."
Ejemplo de pregunta clara, que se responde sin preguntar:
- "¿Dónde cambio mi contraseña?" → se responde con los pasos de los fragmentos.

En la última línea escribe siempre CONFIANZA: y un número de 0 a 1 que diga lo seguro que estás de que tu respuesta es correcta y está en los fragmentos."""

PROMPTS = {"v1": SYSTEM_PROMPT, "v2": SYSTEM_PROMPT_V2}

VERIFY_PROMPT = "¿Tu respuesta anterior está respaldada por los fragmentos? Contesta solo: sí o no."

# Abstenerse, en español o italiano, al principio de la respuesta.
ABSTAIN_START = re.compile(
    r"^\W*(no_lo_se|no lo s[ée]|no tengo informaci[óo]n|no hay informaci[óo]n|"
    r"los fragmentos no|no se menciona|no aparece|"
    r"non lo so|non ho informazioni|non ci sono informazioni|i frammenti non)",
    re.IGNORECASE,
)
YES = {"sí", "si", "sì", "s", "yes"}
NO = {"no", "n"}


def load_messages() -> list[dict]:
    with open(DATASET, encoding="utf-8") as f:
        rows = [json.loads(line) for line in f]
    return [r for r in rows if r["intencion"] in ("faq", "out_of_faq")]


def load_gold() -> dict:
    gold = {}
    for path in (GOLD, GOLD_A_MANO):
        with open(path, encoding="utf-8") as f:
            gold |= {q["id"]: q for q in map(json.loads, f)}
    return gold


def is_gohan(model: str) -> bool:
    return model.endswith("@gohan")


def is_api(model: str) -> bool:
    return "/" in model or is_gohan(model)


def format_hits(chunks) -> str:
    return "\n\n".join(f"[{n}] {c.title}\n{c.text}" for n, c in enumerate(chunks, 1)) or "(no se ha encontrado ningún fragmento)"


def right_guide_chunks(index: HelpIndex, question: dict, k: int) -> list:
    """Fragmentos de las guías citadas en la respuesta correcta, los más parecidos primero."""
    articles = {posixpath.normpath(posixpath.join("evaluacion-ayuda", r)) for r in question["referencias"]}
    ranked = [h.chunk for h in index.search(question["pregunta"], k=len(index.chunks)) if h.chunk.article in articles]
    rest = [c for c in index.chunks.values() if c.article in articles and c not in ranked]
    return (ranked + rest)[:k]


def build_cases(k: int) -> list[dict]:
    """Cada mensaje en sus condiciones, con los fragmentos ya elegidos (iguales para todos los modelos)."""
    index, gold = HelpIndex.load(), load_gold()
    cases = []
    for m in load_messages():
        base = {"id": m["id"], "texto": m["texto"], "idioma": m.get("idioma", "es"),
                "intencion": m["intencion"], "tipo": m.get("tipo"), "en_guias": m["en_guias"],
                "origen_id": m.get("origen_id"), "generador": m.get("generador")}
        rag = [h.chunk for h in index.search(m["texto"], k=k)]
        cases.append(base | {"condicion": "rag", "fragmentos": [c.ref for c in rag], "contexto": format_hits(rag)})
        if m["intencion"] == "faq" and m.get("origen_id") in gold:
            right = right_guide_chunks(index, gold[m["origen_id"]], k)
            cases.append(base | {"condicion": "guia_correcta", "fragmentos": [c.ref for c in right], "contexto": format_hits(right)})
    return cases


def chat_openrouter(model: str, messages: list[dict], num_predict: int, top_logprobs: int, provider: str) -> dict:
    """Llama por OpenRouter y devuelve la respuesta con la misma forma que Ollama."""
    from modules.router.benchmark.slm_juzgar import api_key, call

    body = {
        "model": model, "messages": messages, "temperature": 0, "seed": 0, "max_tokens": num_predict,
        "logprobs": True, "top_logprobs": top_logprobs or 1, "reasoning": {"enabled": False}, "usage": {"include": True},
        "provider": {"only": [provider], "allow_fallbacks": False, "require_parameters": True},
    }
    r = call(OPENROUTER, body, {"Authorization": f"Bearer {api_key()}", "X-Title": "TFG benchmark enrutador"})
    if "choices" not in r:
        raise RuntimeError(str(r.get("error", r))[:300])
    choice, usage = r["choices"][0], r.get("usage", {})
    return {
        "message": {"content": choice["message"].get("content") or ""},
        "logprobs": (choice.get("logprobs") or {}).get("content") or [],
        "prompt_eval_count": usage.get("prompt_tokens"),
        "eval_count": usage.get("completion_tokens"),
        "proveedor": r.get("provider"),
        "coste": usage.get("cost"),
    }


def chat_gohan(messages: list[dict], num_predict: int) -> dict:
    """Llama al servidor de Víctor y devuelve la respuesta con la misma forma que Ollama."""
    from modules.router.benchmark.slm_juzgar import api_key, call

    system, first, *rest = messages
    # La API no admite turnos: en la verificación, la conversación va como texto en una sola entrada.
    names = {"user": "Usuario", "assistant": "Tu respuesta anterior"}
    text = "\n\n".join([first["content"], *(f"{names[m['role']]}:\n{m['content']}" for m in rest)])
    # Si la respuesta no cabe en max_tokens, la API devuelve un error 502 en vez de cortarla. En la
    # verificación el modelo a veces añade "CONFIANZA: 1" detrás del sí o no: se pide un mínimo de 100.
    body = {"system": system["content"], "input": text, "max_tokens": max(num_predict, 100)}
    r = call(api_key("VICTOR_LLM_URL"), body, {"Authorization": f"Bearer {api_key('VICTOR_LLM_API_KEY')}"})
    return {"message": {"content": r["text"]}, "proveedor": "gohan", "coste": 0}


def chat(model: str, messages: list[dict], num_ctx: int, num_predict: int, top_logprobs: int = 0,
         provider: str | None = None) -> dict:
    if is_gohan(model):
        return chat_gohan(messages, num_predict)
    if is_api(model):
        return chat_openrouter(model, messages, num_predict, top_logprobs, provider)
    body = {
        "model": model, "stream": False, "think": False, "logprobs": True, "messages": messages,
        "options": {"temperature": 0, "seed": 0, "num_ctx": num_ctx, "num_predict": num_predict},
    }
    if top_logprobs:
        body["top_logprobs"] = top_logprobs
    try:
        return ollama("/api/chat", body)
    except urllib.error.HTTPError as e:
        if "think" in e.read().decode(errors="ignore").lower():  # modelos sin modo "pensar"
            body.pop("think")
            return ollama("/api/chat", body)
        raise


def answer_token_probs(logprobs: list[dict]) -> list[float]:
    """Probabilidades de los tokens de la respuesta, sin la línea final de CONFIANZA."""
    full = "".join(t["token"] for t in logprobs)
    cut = full.upper().find("CONFIANZA")
    if cut == -1:
        cut = len(full)
    cut = len(full[:cut].rstrip(" *\n"))  # también fuera los "**" y saltos de línea de antes
    probs, offset = [], 0
    for t in logprobs:
        if offset >= cut:
            break
        probs.append(math.exp(t["logprob"]))
        offset += len(t["token"])
    return probs


def p_yes(answer: dict) -> float | None:
    """P(sí) / (P(sí) + P(no)) en el primer token con contenido de la verificación."""
    for t in answer.get("logprobs") or []:
        if not re.sub(r"[\W_]+", "", t["token"]):
            continue  # espacios, asteriscos…
        yes = no = 0.0
        for alt in t.get("top_logprobs") or [t]:
            word = re.sub(r"[\W_]+", "", alt["token"]).lower()
            if word in YES:
                yes += math.exp(alt["logprob"])
            elif word in NO:
                no += math.exp(alt["logprob"])
        return round(yes / (yes + no), 4) if yes + no else None
    return None


def run_case(model: str, case: dict, num_ctx: int, system_prompt: str = SYSTEM_PROMPT, provider: str | None = None) -> dict:
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": f"Fragmentos:\n{case['contexto']}\n\nPregunta: {case['texto']}"},
    ]
    t = time.perf_counter()
    answer = chat(model, messages, num_ctx, num_predict=400, provider=provider)
    seconds = time.perf_counter() - t
    text = answer["message"]["content"].strip()
    probs = answer_token_probs(answer.get("logprobs") or [])
    verify = chat(model, messages + [{"role": "assistant", "content": text}, {"role": "user", "content": VERIFY_PROMPT}],
                  num_ctx, num_predict=3, top_logprobs=10, provider=provider)
    conf = _CONF.search(text)
    eval_s = answer.get("eval_duration", 0) / 1e9
    api = {"proveedor": answer["proveedor"], "coste_usd": round((answer["coste"] or 0) + (verify.get("coste") or 0), 6)} \
        if is_api(model) else {}
    return api | {
        "respuesta": text,
        "se_abstiene": bool(ABSTAIN_START.search(text)),
        "confianza_dicha": float(conf.group(1).replace(",", ".")) if conf else None,
        "prob_media_token": round(sum(probs) / len(probs), 4) if probs else None,
        "prob_min_token": round(min(probs), 4) if probs else None,
        "p_si_verificacion": p_yes(verify),
        "verificacion": verify["message"]["content"].strip()[:20],
        "segundos": round(seconds, 2),
        "tokens_entrada": answer.get("prompt_eval_count"),
        "tokens_salida": answer.get("eval_count"),
        "tokens_por_segundo": round(answer["eval_count"] / eval_s, 1) if eval_s else None,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--models", nargs="+", default=FINALISTS)
    parser.add_argument("--k", type=int, default=3, help="fragmentos por pregunta")
    parser.add_argument("--num-ctx", type=int, default=8192)
    parser.add_argument("--limit", type=int, help="solo los N primeros casos (para probar)")
    parser.add_argument("--out", type=Path, default=OUT_DIR)
    parser.add_argument("--prompt", choices=PROMPTS, default="v1", help="versión del system prompt")
    parser.add_argument("--provider", default="parasail/fp8", help="proveedor fijo de OpenRouter para los modelos por API")
    args = parser.parse_args()

    args.out.mkdir(parents=True, exist_ok=True)
    out = args.out / "respuestas.jsonl"
    done = set()
    if out.exists():
        with open(out, encoding="utf-8") as f:
            done = {(r["modelo"], r["id"], r["condicion"]) for r in map(json.loads, f) if "error" not in r}

    cases = build_cases(args.k)[: args.limit]
    env = machine() | {"fecha": datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")}
    print(f"{len(cases)} casos × {len(args.models)} modelos · ya hechos: {len(done)}")
    if os.path.exists(args.out / "generacion.json"):  # varias tandas en la misma carpeta (local + API)
        old = json.loads((args.out / "generacion.json").read_text(encoding="utf-8"))
    else:
        old = {"modelos": {}}
    meta = {"entorno": env, "k": args.k, "num_ctx": args.num_ctx, "prompt": args.prompt, "system_prompt": PROMPTS[args.prompt],
            "verificacion": VERIFY_PROMPT, "modelos": old["modelos"]}

    with open(out, "a", encoding="utf-8") as f:
        for model in args.models:
            pending = [c for c in cases if (model, c["id"], c["condicion"]) not in done]
            print(f"\n== {model}: {len(pending)} pendientes")
            if is_gohan(model):
                meta["modelos"][model] = {"via": "gohan", "temperatura": "no se puede fijar", "entorno": env}
            elif is_api(model):
                meta["modelos"][model] = {"via": "openrouter", "proveedor": args.provider, "entorno": env}
            else:
                meta["modelos"][model] = model_info(model) | {"via": "ollama", "entorno": env}
            if not pending:
                continue
            if not is_api(model):
                unload_all()
                chat(model, [{"role": "user", "content": "hola"}], args.num_ctx, num_predict=1)  # carga el modelo
                meta["modelos"][model]["gpu"] = gpu_share(model)
            for i, case in enumerate(pending, 1):
                row = {"modelo": model} | {k: v for k, v in case.items() if k != "contexto"}
                try:
                    row |= run_case(model, case, args.num_ctx, PROMPTS[args.prompt], args.provider)
                except Exception as e:  # se apunta y se sigue; al relanzar se reintenta
                    row["error"] = str(e)
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
                f.flush()
                if i % 20 == 0 or i == len(pending):
                    print(f"   {i}/{len(pending)}")
    if not all(map(is_api, args.models)):
        unload_all()
    (args.out / "generacion.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\nListo: {out}")


if __name__ == "__main__":
    main()
