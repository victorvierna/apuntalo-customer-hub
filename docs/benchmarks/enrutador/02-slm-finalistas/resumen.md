# SLM finalistas: resumen

1156 respuestas, 1156 con resultado (las demás esperan a los jueces). Resuelto = el tribunal da al menos 1; error = 0, o responder a una trampa.

## Con los fragmentos de la guía correcta (mide solo al SLM) · español

| Modelo | Mensajes | Resuelve | Errores | Al LLM | Sin juzgar | Trampas calladas | Nota media | s/resp. |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| qwen3.5:4b | 137 | 58 % | 8 % | 34 % | 0 | 37/40 | 1,23 | 2,8 |
| ministral-3:3b | 137 | 53 % | 20 % | 28 % | 0 | 35/40 | 0,95 | 1,6 |
| granite4:3b | 137 | 44 % | 26 % | 30 % | 0 | 28/40 | 0,94 | 0,8 |
| gemma4:e2b | 137 | 38 % | 2 % | 60 % | 0 | 40/40 | 1,31 | 0,3 |

AUROC de cada señal (¿separa las respuestas buenas de las malas?) y % que resuelve el SLM con el mejor umbral que deja ≤ 5 % de errores:

| Modelo | Confianza que dice | Prob. media de tokens | Prob. mínima de tokens | Verificación sí/no |
|---|---|---|---|---|
| qwen3.5:4b | 0,78 · 39 % | 0,55 · 33 % | 0,67 · 45 % | 0,85 · 56 % |
| ministral-3:3b | 0,48 · 15 % | 0,62 · 24 % | 0,78 · 39 % | 0,58 · 23 % |
| granite4:3b | 0,78 · 9 % | 0,78 · 20 % | 0,55 · 9 % | 0,80 · 19 % |
| gemma4:e2b | 0,49 · 38 % | – · – | – · – | 0,60 · 38 % |

Qué hay dentro de lo que va al LLM, con la mejor señal y ese mismo umbral. **De más** = el SLM había respondido bien y el umbral lo frena. Si se calla en una pregunta de las guías no se sabe si habría acertado, porque no hay respuesta que juzgar:

| Modelo | Al LLM | Bien: fuera de las guías | Bien: frena una respuesta mala | De más: frena una buena | Sin medir: se calla en una de las guías |
|---|---:|---:|---:|---:|---:|
| qwen3.5:4b | 54 de 137 (39 %) | 37 | 5 | 2 | 10 |
| ministral-3:3b | 78 de 137 (57 %) | 35 | 21 | 19 | 3 |
| granite4:3b | 104 de 137 (76 %) | 28 | 30 | 33 | 13 |
| gemma4:e2b | 82 de 137 (60 %) | 40 | 0 | 0 | 42 |

## Con los fragmentos de la guía correcta (mide solo al SLM) · italiano

| Modelo | Mensajes | Resuelve | Errores | Al LLM | Sin juzgar | Trampas calladas | Nota media | s/resp. |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| qwen3.5:4b | 30 | 73 % | 10 % | 17 % | 0 | 5/5 | 1,12 | 2,6 |
| ministral-3:3b | 30 | 60 % | 27 % | 13 % | 0 | 3/5 | 0,79 | 2,1 |
| granite4:3b | 30 | 57 % | 20 % | 23 % | 0 | 5/5 | 0,87 | 0,8 |
| gemma4:e2b | 30 | 50 % | 3 % | 47 % | 0 | 5/5 | 1,00 | 0,4 |

AUROC de cada señal (¿separa las respuestas buenas de las malas?) y % que resuelve el SLM con el mejor umbral que deja ≤ 5 % de errores:

| Modelo | Confianza que dice | Prob. media de tokens | Prob. mínima de tokens | Verificación sí/no |
|---|---|---|---|---|
| qwen3.5:4b | 0,69 · 47 % | 0,48 · 33 % | 0,64 · 57 % | 0,71 · 47 % |
| ministral-3:3b | 0,40 · 13 % | 0,65 · 33 % | 0,81 · 40 % | 0,44 · 7 % |
| granite4:3b | 0,72 · 7 % | 0,51 · 0 % | 0,38 · 0 % | 0,64 · 7 % |
| gemma4:e2b | 0,50 · 50 % | – · – | – · – | 0,30 · 50 % |

Qué hay dentro de lo que va al LLM, con la mejor señal y ese mismo umbral. **De más** = el SLM había respondido bien y el umbral lo frena. Si se calla en una pregunta de las guías no se sabe si habría acertado, porque no hay respuesta que juzgar:

| Modelo | Al LLM | Bien: fuera de las guías | Bien: frena una respuesta mala | De más: frena una buena | Sin medir: se calla en una de las guías |
|---|---:|---:|---:|---:|---:|
| qwen3.5:4b | 12 de 30 (40 %) | 5 | 2 | 5 | 0 |
| ministral-3:3b | 17 de 30 (57 %) | 3 | 7 | 6 | 1 |
| granite4:3b | 28 de 30 (93 %) | 5 | 6 | 15 | 2 |
| gemma4:e2b | 14 de 30 (47 %) | 5 | 0 | 0 | 9 |

## Con el RAG actual (BM25) · español

| Modelo | Mensajes | Resuelve | Errores | Al LLM | Sin juzgar | Trampas calladas | Nota media | s/resp. |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| qwen3.5:4b | 137 | 50 % | 12 % | 38 % | 0 | 37/40 | 1,12 | 2,9 |
| ministral-3:3b | 137 | 43 % | 28 % | 28 % | 0 | 35/40 | 0,83 | 1,9 |
| granite4:3b | 137 | 40 % | 26 % | 34 % | 0 | 28/40 | 0,90 | 0,8 |
| gemma4:e2b | 137 | 34 % | 7 % | 59 % | 0 | 40/40 | 1,07 | 0,3 |

AUROC de cada señal (¿separa las respuestas buenas de las malas?) y % que resuelve el SLM con el mejor umbral que deja ≤ 5 % de errores:

| Modelo | Confianza que dice | Prob. media de tokens | Prob. mínima de tokens | Verificación sí/no |
|---|---|---|---|---|
| qwen3.5:4b | 0,71 · 32 % | 0,65 · 28 % | 0,70 · 38 % | 0,85 · 42 % |
| ministral-3:3b | 0,61 · 13 % | 0,63 · 20 % | 0,77 · 26 % | 0,72 · 22 % |
| granite4:3b | 0,64 · 7 % | 0,65 · 18 % | 0,57 · 12 % | 0,74 · 18 % |
| gemma4:e2b | 0,49 · 0 % | – · – | – · – | 0,77 · 33 % |

Qué hay dentro de lo que va al LLM, con la mejor señal y ese mismo umbral. **De más** = el SLM había respondido bien y el umbral lo frena. Si se calla en una pregunta de las guías no se sabe si habría acertado, porque no hay respuesta que juzgar:

| Modelo | Al LLM | Bien: fuera de las guías | Bien: frena una respuesta mala | De más: frena una buena | Sin medir: se calla en una de las guías |
|---|---:|---:|---:|---:|---:|
| qwen3.5:4b | 74 de 137 (54 %) | 37 | 10 | 12 | 15 |
| ministral-3:3b | 96 de 137 (70 %) | 35 | 34 | 23 | 4 |
| granite4:3b | 106 de 137 (77 %) | 28 | 30 | 30 | 18 |
| gemma4:e2b | 86 de 137 (63 %) | 40 | 3 | 2 | 41 |

## Con el RAG actual (BM25) · italiano

| Modelo | Mensajes | Resuelve | Errores | Al LLM | Sin juzgar | Trampas calladas | Nota media | s/resp. |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| qwen3.5:4b | 30 | 20 % | 33 % | 47 % | 0 | 5/5 | 0,50 | 2,5 |
| ministral-3:3b | 30 | 23 % | 40 % | 37 % | 0 | 3/5 | 0,44 | 1,4 |
| granite4:3b | 30 | 30 % | 43 % | 27 % | 0 | 5/5 | 0,45 | 0,7 |
| gemma4:e2b | 30 | 17 % | 10 % | 73 % | 0 | 5/5 | 0,62 | 0,3 |

AUROC de cada señal (¿separa las respuestas buenas de las malas?) y % que resuelve el SLM con el mejor umbral que deja ≤ 5 % de errores:

| Modelo | Confianza que dice | Prob. media de tokens | Prob. mínima de tokens | Verificación sí/no |
|---|---|---|---|---|
| qwen3.5:4b | 0,90 · 0 % | 0,92 · 17 % | 0,67 · 10 % | 0,83 · 7 % |
| ministral-3:3b | 0,60 · 3 % | 0,67 · 3 % | 0,70 · 17 % | 0,67 · 13 % |
| granite4:3b | 0,49 · 3 % | 0,36 · 0 % | 0,43 · 0 % | 0,62 · 10 % |
| gemma4:e2b | 0,50 · 0 % | – · – | – · – | 0,83 · 17 % |

Qué hay dentro de lo que va al LLM, con la mejor señal y ese mismo umbral. **De más** = el SLM había respondido bien y el umbral lo frena. Si se calla en una pregunta de las guías no se sabe si habría acertado, porque no hay respuesta que juzgar:

| Modelo | Al LLM | Bien: fuera de las guías | Bien: frena una respuesta mala | De más: frena una buena | Sin medir: se calla en una de las guías |
|---|---:|---:|---:|---:|---:|
| qwen3.5:4b | 24 de 30 (80 %) | 5 | 9 | 1 | 9 |
| ministral-3:3b | 24 de 30 (80 %) | 3 | 11 | 2 | 8 |
| granite4:3b | 26 de 30 (87 %) | 5 | 12 | 6 | 3 |
| gemma4:e2b | 24 de 30 (80 %) | 5 | 2 | 0 | 17 |

