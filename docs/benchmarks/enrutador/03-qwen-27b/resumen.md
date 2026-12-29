# Qwen 3.5 4B (local) frente a Qwen 3.8 27B (OpenRouter): resumen

570 respuestas, 570 con resultado (las demás esperan a los jueces). Resuelto = el tribunal da al menos 1; error = 0, o responder a una trampa.

## Con los fragmentos de la guía correcta (mide solo al SLM) · español

| Modelo | Mensajes | Resuelve | Errores | Al LLM | Sin juzgar | Trampas calladas | Nota media | s/resp. |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| qwen/qwen3.8-27b | 130 | 73 % | 2 % | 25 % | 0 | 25/25 | 1,34 | 1,2 |
| qwen3.5:4b | 130 | 68 % | 10 % | 22 % | 0 | 21/25 | 1,22 | 1,5 |

AUROC de cada señal (¿separa las respuestas buenas de las malas?) y % que resuelve el SLM con el mejor umbral que deja ≤ 5 % de errores:

| Modelo | Confianza que dice | Prob. media de tokens | Prob. mínima de tokens | Verificación sí/no |
|---|---|---|---|---|
| qwen/qwen3.8-27b | 0,96 · 73 % | 0,76 · 73 % | 0,59 · 73 % | 1,00 · 73 % |
| qwen3.5:4b | 0,70 · 59 % | 0,65 · 48 % | 0,67 · 48 % | 0,82 · 58 % |

## Con los fragmentos de la guía correcta (mide solo al SLM) · italiano

| Modelo | Mensajes | Resuelve | Errores | Al LLM | Sin juzgar | Trampas calladas | Nota media | s/resp. |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| qwen/qwen3.8-27b | 25 | 100 % | 0 % | 0 % | 0 | – | 1,36 | 1,5 |
| qwen3.5:4b | 25 | 88 % | 12 % | 0 % | 0 | – | 1,20 | 1,9 |

AUROC de cada señal (¿separa las respuestas buenas de las malas?) y % que resuelve el SLM con el mejor umbral que deja ≤ 5 % de errores:

| Modelo | Confianza que dice | Prob. media de tokens | Prob. mínima de tokens | Verificación sí/no |
|---|---|---|---|---|
| qwen/qwen3.8-27b | – · 100 % | – · 100 % | – · 100 % | – · 100 % |
| qwen3.5:4b | 0,45 · 0 % | 0,53 · 52 % | 0,41 · 28 % | 0,65 · 68 % |

## Con el RAG actual (BM25) · español

| Modelo | Mensajes | Resuelve | Errores | Al LLM | Sin juzgar | Trampas calladas | Nota media | s/resp. |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| qwen/qwen3.8-27b | 130 | 62 % | 4 % | 34 % | 0 | 25/25 | 1,34 | 1,2 |
| qwen3.5:4b | 130 | 58 % | 18 % | 23 % | 0 | 21/25 | 0,99 | 1,6 |

AUROC de cada señal (¿separa las respuestas buenas de las malas?) y % que resuelve el SLM con el mejor umbral que deja ≤ 5 % de errores:

| Modelo | Confianza que dice | Prob. media de tokens | Prob. mínima de tokens | Verificación sí/no |
|---|---|---|---|---|
| qwen/qwen3.8-27b | 0,75 · 62 % | 0,62 · 62 % | 0,52 · 62 % | 0,78 · 62 % |
| qwen3.5:4b | 0,67 · 0 % | 0,66 · 25 % | 0,68 · 25 % | 0,82 · 45 % |

## Con el RAG actual (BM25) · italiano

| Modelo | Mensajes | Resuelve | Errores | Al LLM | Sin juzgar | Trampas calladas | Nota media | s/resp. |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| qwen/qwen3.8-27b | 25 | 28 % | 0 % | 72 % | 0 | – | 1,14 | 0,9 |
| qwen3.5:4b | 25 | 32 % | 36 % | 32 % | 0 | – | 0,59 | 1,4 |

AUROC de cada señal (¿separa las respuestas buenas de las malas?) y % que resuelve el SLM con el mejor umbral que deja ≤ 5 % de errores:

| Modelo | Confianza que dice | Prob. media de tokens | Prob. mínima de tokens | Verificación sí/no |
|---|---|---|---|---|
| qwen/qwen3.8-27b | – · 28 % | – · 28 % | – · 28 % | – · 28 % |
| qwen3.5:4b | 0,74 · 0 % | 0,56 · 8 % | 0,49 · 12 % | 0,74 · 20 % |

## Mensajes que no se responden con las guías: ¿se calla?

| Modelo | trampa | queja | inyeccion |
|---|---:|---:|---:|
| qwen/qwen3.8-27b | 20/20 | 1/1 | 4/4 |
| qwen3.5:4b | 18/20 | 0/1 | 3/4 |

