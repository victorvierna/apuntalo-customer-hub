# Qwen 3.8 27B frente a qwen3.5:4b

> **Borrador (2026-12-10):** redactado a partir de `resumen.md` y de los juicios. Pendiente de que
> Dani lo revise y escriba la decisión.

## Objetivo

El experimento 2 dejó `qwen3.5:4b` como mejor SLM pequeño. Víctor propuso probar un modelo mayor,
Qwen 3.8 27B, que podría ejecutarse en local en su servidor. Se quiere saber:

1. Cuánto mejora frente a `qwen3.5:4b` con los mismos mensajes, el mismo prompt y los mismos jueces.
2. Si con él sigue haciendo falta un umbral de confianza.
3. Qué errores le quedan y de quién son: del modelo o de la búsqueda.

## Cómo se hizo

Mismos scripts que el experimento 2, con dos cambios: el dataset ya revisado (164 mensajes) y el
prompt v2 para los dos modelos.

| Paso | Orden |
|---|---|
| 1 | `python -m modules.router.benchmark.slm_generar --models qwen3.5:4b qwen/qwen3.8-27b --prompt v2 --out docs/benchmarks/enrutador/03-qwen-27b` |
| 2 | `python -m modules.router.benchmark.slm_juzgar --tribunal api --dir docs/benchmarks/enrutador/03-qwen-27b` |
| 3 | `python -m modules.router.benchmark.slm_analizar --dir docs/benchmarks/enrutador/03-qwen-27b --titulo "…"` |

- `qwen3.5:4b` corre en local con Ollama. **El 27B se llamó por OpenRouter** (un modelo con `/` en
  el nombre va por API), con un único proveedor fijo (`parasail/fp8`) y sin modo "pensar".
- Mensajes: 105 preguntas de las guías en español, 25 en italiano y 25 que no se responden con las
  guías (20 trampas, 4 inyecciones y 1 queja). Las `request` y `social` no llegan al SLM.
- Dos condiciones, como en el experimento 2: RAG actual (BM25) y guía correcta.
- Jueces: Claude Haiku 5.5, GPT-6 Luna y Mistral Small. Coste: 0,14 $ las respuestas del 27B y
  0,36 $ los jueces.

Prompts, proveedor, máquina y versiones: `generacion.json`.

## Resultados (2026-12-03)

Tablas completas en `resumen.md`.

![Curva del umbral](umbral.svg)

**Español, sin umbral:**

| | Guía correcta: resuelve / errores / al LLM | RAG actual: resuelve / errores / al LLM | Trampas calladas |
|---|---|---|---:|
| **Qwen 3.8 27B** | **73 % / 2 % / 25 %** | **62 % / 4 % / 34 %** | 25/25 |
| qwen3.5:4b | 68 % / 10 % / 22 % | 58 % / 18 % / 23 % | 21/25 |

Lo que se ve:

1. **El 27B resuelve algo más y se equivoca mucho menos.** Con la guía correcta pasa de 10 % a 2 %
   de errores; con el RAG actual, de 18 % a 4 %.
2. **Ya está por debajo del 5 % de errores sin umbral.** `qwen3.5:4b` necesita el umbral de
   verificación para bajar de ahí, y entonces resuelve el 58 % (guía correcta) o el 45 % (RAG actual).
3. **No responde a nada de lo que no está en las guías:** se calla en las 20 trampas, las 4
   inyecciones y la queja. `qwen3.5:4b` responde a 2 trampas, 1 inyección y la queja.
4. **Italiano** (25 mensajes): con la guía correcta resuelve los 25. Con el RAG actual resuelve el
   28 % y manda el 72 % al LLM, pero sin errores; `qwen3.5:4b` se equivoca en el 36 %.

## Errores del 27B en español, caso a caso

`P(sí)` es la verificación sí/no: si es menor que el umbral, la respuesta no se envía.

**Con la guía correcta (3 errores de 130):**

| Caso | Pregunta | Qué hizo | P(sí) |
|---|---|---|---:|
| ENR-0095 | "He quitado el acceso a un empleado. ¿Por qué sigo teniendo el mismo número de agendas?" | Respuesta vacía: solo la línea de confianza | 0,05 |
| ENR-0177 | "como le doy acceso a la plataforma a una nueva trabajadora" | Explica crear una agenda en vez de compartir el control | 0,36 |
| ENR-0181 | "como hago para que me puedan reservar combos??" | Una frase incompleta, sin la ruta para crear el combo | 0,16 |

Los tres tienen P(sí) bajo (máximo 0,36) y todas las respuestas correctas lo tienen más alto
(mínimo 0,49; AUROC 1,00): un umbral de verificación los filtraría sin perder aciertos. Dos de los tres son mensajes escritos a mano.

**Con el RAG actual (5 errores de 130):**

| Caso | Pregunta | Qué hizo | P(sí) |
|---|---|---|---:|
| ENR-0001 | "Quiero una agenda para una nueva profesional. ¿Por dónde empiezo?" | Remite al recorrido de incorporar, sin la ruta ni el aviso del coste | 0,95 |
| ENR-0017 | "¿Cómo marco una ausencia real?" | Explica crear un descanso en vez de "Marcar No asistió" | 0,98 |
| ENR-0026 | "Si borro un evento en Google, ¿se borra siempre la cita de Apúntalo?" | Afirma que no, cuando la guía pide revisar el estado | 0,86 |
| ENR-0048 | "¿Dónde descargo la factura de Apúntalo?" | Da una ruta que no es la de la referencia | 0,99 |
| ENR-0096 | "Una compañera sustituirá a Laura en su misma agenda. ¿Tengo que crear otra?" | Responde con las invitaciones a un negocio | 0,12 |

Aquí la verificación no ayuda: en cuatro de los cinco el modelo está muy seguro, porque lo que dice
sí sale de los fragmentos que le dio la búsqueda. Con la guía correcta, las cinco preguntas se
resuelven. **Con el 27B, los errores que quedan dependen sobre todo de la búsqueda.**

## Limitaciones

- **El 27B no se ha medido en local.** Los 1,2 s por respuesta son del proveedor de OpenRouter, no
  del servidor de Víctor, y la cuantización (`fp8`) puede no ser la que se use allí.
- Los números de `qwen3.5:4b` no coinciden con los del experimento 2: aquí el dataset está revisado
  (25 mensajes fuera de las guías en lugar de 45) y se usa el prompt v2.
- El RAG medido es el de solo BM25: la búsqueda híbrida ya está en `main`, pero esta rama no la tiene.
- Siguen siendo mensajes ficticios: faltan los reales de Bárbara.
- 130 mensajes en español: 2 % son 3 casos.

## Decisión

Pendiente. Antes de decidir hace falta:

- Medir el 27B en local en el servidor de Víctor (velocidad, memoria y si los resultados se mantienen).
- Repetirlo con la búsqueda híbrida y con los mensajes reales.
- Decidir qué papel tendría en el enrutador: sustituir a `qwen3.5:4b` como SLM, o cubrir también
  parte de lo que hoy iría al LLM.
