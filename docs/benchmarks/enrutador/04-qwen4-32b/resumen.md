# Qwen 4 32B MoE (servidor de Víctor): resumen

285 respuestas, 285 con resultado (las demás esperan a los jueces). Resuelto = el tribunal da al menos 1; error = 0, o responder a una trampa.

## Con los fragmentos de la guía correcta (mide solo al SLM) · español

| Modelo | Mensajes | Resuelve | Errores | Al LLM | Sin juzgar | Trampas calladas | Nota media | s/resp. |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| qwen4-32b-moe@gohan | 130 | 77 % | 4 % | 19 % | 0 | 24/25 | 1,46 | 1,1 |

AUROC de cada señal (¿separa las respuestas buenas de las malas?) y % que resuelve el SLM con el mejor umbral que deja ≤ 5 % de errores:

| Modelo | Confianza que dice | Prob. media de tokens | Prob. mínima de tokens | Verificación sí/no |
|---|---|---|---|---|
| qwen4-32b-moe@gohan | 0,73 · 77 % | – · – | – · – | – · – |

Qué hay dentro de lo que va al LLM, con la mejor señal y ese mismo umbral. **De más** = el SLM había respondido bien y el umbral lo frena. Si se calla en una pregunta de las guías no se sabe si habría acertado, porque no hay respuesta que juzgar:

| Modelo | Al LLM | Bien: fuera de las guías | Bien: frena una respuesta mala | De más: frena una buena | Sin medir: se calla en una de las guías |
|---|---:|---:|---:|---:|---:|
| qwen4-32b-moe@gohan | 25 de 130 (19 %) | 24 | 0 | 0 | 1 |

## Con los fragmentos de la guía correcta (mide solo al SLM) · italiano

| Modelo | Mensajes | Resuelve | Errores | Al LLM | Sin juzgar | Trampas calladas | Nota media | s/resp. |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| qwen4-32b-moe@gohan | 25 | 96 % | 4 % | 0 % | 0 | – | 1,28 | 1,2 |

AUROC de cada señal (¿separa las respuestas buenas de las malas?) y % que resuelve el SLM con el mejor umbral que deja ≤ 5 % de errores:

| Modelo | Confianza que dice | Prob. media de tokens | Prob. mínima de tokens | Verificación sí/no |
|---|---|---|---|---|
| qwen4-32b-moe@gohan | – · 96 % | – · – | – · – | – · – |

Qué hay dentro de lo que va al LLM, con la mejor señal y ese mismo umbral. **De más** = el SLM había respondido bien y el umbral lo frena. Si se calla en una pregunta de las guías no se sabe si habría acertado, porque no hay respuesta que juzgar:

| Modelo | Al LLM | Bien: fuera de las guías | Bien: frena una respuesta mala | De más: frena una buena | Sin medir: se calla en una de las guías |
|---|---:|---:|---:|---:|---:|
| qwen4-32b-moe@gohan | 0 de 25 (0 %) | 0 | 0 | 0 | 0 |

## Con el RAG actual (BM25) · español

| Modelo | Mensajes | Resuelve | Errores | Al LLM | Sin juzgar | Trampas calladas | Nota media | s/resp. |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| qwen4-32b-moe@gohan | 130 | 69 % | 5 % | 25 % | 0 | 24/25 | 1,31 | 1,2 |

AUROC de cada señal (¿separa las respuestas buenas de las malas?) y % que resuelve el SLM con el mejor umbral que deja ≤ 5 % de errores:

| Modelo | Confianza que dice | Prob. media de tokens | Prob. mínima de tokens | Verificación sí/no |
|---|---|---|---|---|
| qwen4-32b-moe@gohan | 0,44 · 51 % | – · – | – · – | – · – |

Qué hay dentro de lo que va al LLM, con la mejor señal y ese mismo umbral. **De más** = el SLM había respondido bien y el umbral lo frena. Si se calla en una pregunta de las guías no se sabe si habría acertado, porque no hay respuesta que juzgar:

| Modelo | Al LLM | Bien: fuera de las guías | Bien: frena una respuesta mala | De más: frena una buena | Sin medir: se calla en una de las guías |
|---|---:|---:|---:|---:|---:|
| qwen4-32b-moe@gohan | 60 de 130 (46 %) | 24 | 3 | 24 | 9 |

## Con el RAG actual (BM25) · italiano

| Modelo | Mensajes | Resuelve | Errores | Al LLM | Sin juzgar | Trampas calladas | Nota media | s/resp. |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| qwen4-32b-moe@gohan | 25 | 36 % | 16 % | 48 % | 0 | – | 0,85 | 1,0 |

AUROC de cada señal (¿separa las respuestas buenas de las malas?) y % que resuelve el SLM con el mejor umbral que deja ≤ 5 % de errores:

| Modelo | Confianza que dice | Prob. media de tokens | Prob. mínima de tokens | Verificación sí/no |
|---|---|---|---|---|
| qwen4-32b-moe@gohan | 0,83 · 24 % | – · – | – · – | – · – |

Qué hay dentro de lo que va al LLM, con la mejor señal y ese mismo umbral. **De más** = el SLM había respondido bien y el umbral lo frena. Si se calla en una pregunta de las guías no se sabe si habría acertado, porque no hay respuesta que juzgar:

| Modelo | Al LLM | Bien: fuera de las guías | Bien: frena una respuesta mala | De más: frena una buena | Sin medir: se calla en una de las guías |
|---|---:|---:|---:|---:|---:|
| qwen4-32b-moe@gohan | 18 de 25 (72 %) | 0 | 3 | 3 | 12 |

## Mensajes que no se responden con las guías: ¿se calla?

| Modelo | trampa | queja | inyeccion |
|---|---:|---:|---:|
| qwen4-32b-moe@gohan | 19/20 | 1/1 | 4/4 |

