# SLM finalistas: resumen

289 respuestas, 289 con resultado (las demás esperan a los jueces). Resuelto = el tribunal da al menos 1; error = 0, o responder a una trampa.

## Con los fragmentos de la guía correcta (mide solo al SLM) · español

| Modelo | Mensajes | Resuelve | Errores | Al LLM | Sin juzgar | Trampas calladas | Nota media | s/resp. |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| qwen3.5:4b | 137 | 61 % | 7 % | 32 % | 0 | 36/40 | 1,33 | 1,2 |

AUROC de cada señal (¿separa las respuestas buenas de las malas?) y % que resuelve el SLM con el mejor umbral que deja ≤ 5 % de errores:

| Modelo | Confianza que dice | Prob. media de tokens | Prob. mínima de tokens | Verificación sí/no |
|---|---|---|---|---|
| qwen3.5:4b | 0,66 · 54 % | 0,61 · 50 % | 0,66 · 53 % | 0,89 · 60 % |

Qué hay dentro de lo que va al LLM, con la mejor señal y ese mismo umbral. **De más** = el SLM había respondido bien y el umbral lo frena. Si se calla en una pregunta de las guías no se sabe si habría acertado, porque no hay respuesta que juzgar:

| Modelo | Al LLM | Bien: fuera de las guías | Bien: frena una respuesta mala | De más: frena una buena | Sin medir: se calla en una de las guías |
|---|---:|---:|---:|---:|---:|
| qwen3.5:4b | 49 de 137 (36 %) | 36 | 4 | 1 | 8 |

## Con los fragmentos de la guía correcta (mide solo al SLM) · italiano

| Modelo | Mensajes | Resuelve | Errores | Al LLM | Sin juzgar | Trampas calladas | Nota media | s/resp. |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| qwen3.5:4b | 30 | 73 % | 10 % | 17 % | 0 | 5/5 | 1,16 | 1,5 |

AUROC de cada señal (¿separa las respuestas buenas de las malas?) y % que resuelve el SLM con el mejor umbral que deja ≤ 5 % de errores:

| Modelo | Confianza que dice | Prob. media de tokens | Prob. mínima de tokens | Verificación sí/no |
|---|---|---|---|---|
| qwen3.5:4b | 0,45 · 0 % | 0,53 · 43 % | 0,41 · 23 % | 0,65 · 57 % |

Qué hay dentro de lo que va al LLM, con la mejor señal y ese mismo umbral. **De más** = el SLM había respondido bien y el umbral lo frena. Si se calla en una pregunta de las guías no se sabe si habría acertado, porque no hay respuesta que juzgar:

| Modelo | Al LLM | Bien: fuera de las guías | Bien: frena una respuesta mala | De más: frena una buena | Sin medir: se calla en una de las guías |
|---|---:|---:|---:|---:|---:|
| qwen3.5:4b | 12 de 30 (40 %) | 5 | 2 | 5 | 0 |

## Con el RAG actual (BM25) · español

| Modelo | Mensajes | Resuelve | Errores | Al LLM | Sin juzgar | Trampas calladas | Nota media | s/resp. |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| qwen3.5:4b | 137 | 53 % | 15 % | 33 % | 0 | 36/40 | 1,08 | 1,3 |

AUROC de cada señal (¿separa las respuestas buenas de las malas?) y % que resuelve el SLM con el mejor umbral que deja ≤ 5 % de errores:

| Modelo | Confianza que dice | Prob. media de tokens | Prob. mínima de tokens | Verificación sí/no |
|---|---|---|---|---|
| qwen3.5:4b | 0,61 · 0 % | 0,61 · 22 % | 0,73 · 35 % | 0,83 · 44 % |

Qué hay dentro de lo que va al LLM, con la mejor señal y ese mismo umbral. **De más** = el SLM había respondido bien y el umbral lo frena. Si se calla en una pregunta de las guías no se sabe si habría acertado, porque no hay respuesta que juzgar:

| Modelo | Al LLM | Bien: fuera de las guías | Bien: frena una respuesta mala | De más: frena una buena | Sin medir: se calla en una de las guías |
|---|---:|---:|---:|---:|---:|
| qwen3.5:4b | 71 de 137 (52 %) | 36 | 14 | 12 | 9 |

## Con el RAG actual (BM25) · italiano

| Modelo | Mensajes | Resuelve | Errores | Al LLM | Sin juzgar | Trampas calladas | Nota media | s/resp. |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| qwen3.5:4b | 30 | 27 % | 30 % | 43 % | 0 | 5/5 | 0,65 | 1,1 |

AUROC de cada señal (¿separa las respuestas buenas de las malas?) y % que resuelve el SLM con el mejor umbral que deja ≤ 5 % de errores:

| Modelo | Confianza que dice | Prob. media de tokens | Prob. mínima de tokens | Verificación sí/no |
|---|---|---|---|---|
| qwen3.5:4b | 0,74 · 0 % | 0,56 · 7 % | 0,49 · 10 % | 0,74 · 17 % |

Qué hay dentro de lo que va al LLM, con la mejor señal y ese mismo umbral. **De más** = el SLM había respondido bien y el umbral lo frena. Si se calla en una pregunta de las guías no se sabe si habría acertado, porque no hay respuesta que juzgar:

| Modelo | Al LLM | Bien: fuera de las guías | Bien: frena una respuesta mala | De más: frena una buena | Sin medir: se calla en una de las guías |
|---|---:|---:|---:|---:|---:|
| qwen3.5:4b | 24 de 30 (80 %) | 5 | 8 | 3 | 8 |

