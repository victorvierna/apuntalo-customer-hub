# Benchmarks

Resultados de los experimentos del TFG. Cada experimento tiene su carpeta y deja todo lo necesario
para repetirlo y para escribir la memoria sin depender de nadie:

| Fichero | Qué contiene | Quién lo escribe |
|---|---|---|
| `resumen.md` | Tabla de resultados, máquina, versiones exactas de los modelos y parámetros | El script |
| `resultados.jsonl` | Los datos en bruto: una fila por modelo y pregunta | El script |
| `respuestas.md` | Las respuestas completas, para leerlas y puntuarlas | El script |
| `*.svg` | Figuras para la memoria, generadas desde `resultados.jsonl` | Un script |
| `informe.md` | Qué se quería averiguar, qué se ha visto, qué se decide y por qué | Una persona |

Un experimento no está terminado hasta que tiene `informe.md`. Si se repite (otro modelo, otra
máquina), se crea una carpeta nueva o se añade una sección al informe con la fecha: los resultados
anteriores no se borran.

## Enrutador

Orden y objetivos en `docs/architecture/enrutador-alternativas.md` (sección 5).

| # | Experimento | Carpeta | Script | Estado |
|---|---|---|---|---|
| 1 | Criba de SLM: 8 modelos, 20 preguntas | `enrutador/01-criba-slm/` | `python -m modules.router.benchmark.criba_slm` | Hecho (2026-11-26). Finalistas: qwen3.5:4b, ministral-3:3b, granite4:3b, gemma4:e2b |
| 2 | SLM finalistas: calidad, confianza y % que va al LLM | `enrutador/02-slm-finalistas/` | `slm_generar`, `slm_juzgar`, `slm_analizar` | En marcha (v1, preguntas de las guías) |
| 2c | Qwen 3.8 27B frente a qwen3.5:4b, con el dataset revisado y el prompt v2 | `enrutador/03-qwen-27b/` | `slm_generar`, `slm_juzgar`, `slm_analizar` | Hecho (2026-12-03), por OpenRouter. Falta medirlo en local y decidir |
| 2d | Qwen 4 32B MoE en el servidor de Víctor, con los mismos casos que el 2c | `enrutador/04-qwen4-32b/` | `slm_generar`, `slm_juzgar`, `slm_analizar` | Hecho (2026-12-30). Falta decidir |
| 2b | LLM candidatos: calidad en las preguntas difíciles, coste y umbral hacia Bárbara | — | — | Pendiente |
| 3 | Clasificador de intención (A–D) | — | — | Pendiente (necesita el dataset) |
| 4 | RAG con y sin datos | — | — | Pendiente |
| 5 | Ahorro final frente a "siempre LLM" y "siempre SLM" | — | — | Pendiente (necesita mensajes reales) |

## Decidido para los siguientes experimentos (2026-11-30)

- **LLM candidatos:** dos tamaños (barato y mediano) de Claude, OpenAI, Gemini y Mistral, y Qwen
  en local en el servidor de Víctor (RTX 5090). Kimi se descarta: no destaca en esta tarea, sus
  servidores están en China (RGPD) y no cabe en la 5090.
- **Una sola ronda con todos**, no eliminatorias por marca: una eliminatoria puede quitar el
  modelo barato que más ahorra. Se elige en la gráfica de coste frente a calidad: el más barato
  que no sea claramente peor que el mejor.
- **Tribunal de jueces:** como los candidatos cubren todas las familias grandes, no hay juez
  neutral. Puntúan 3 jueces de familias distintas, un modelo nunca se juzga a sí mismo, y una
  persona puntúa una muestra (~100) para medir cuánto coincide el tribunal con ella.
- **Italiano:** Apúntalo tiene algún cliente italiano. Las guías están en español, así que el
  sistema tiene que entender la pregunta en italiano, buscar en español y responder en italiano.
  El dataset lleva un subconjunto en italiano y se mide por separado: SLM, LLM, clasificador y RAG
  (BM25 busca por palabras y fallará; e5 es multilingüe). Opción a comparar: mandar todo lo que no
  esté en español directamente al LLM.
- **Italiano, aplazado a "mejoras" (2026-12-01, decisión de Dani):** el núcleo del TFG se centra en
  español. La mejora prevista es un **conector de traducción**: si el mensaje no está en español, se
  traduce al español antes de entrar al enrutador (que así lo recibe todo en español) y la respuesta
  se traduce de vuelta al idioma del cliente antes de enviarla. Las 25 preguntas en italiano del
  dataset se conservan para medir esa mejora cuando se haga. Lo visto hasta ahora (benchmark 2): con
  el RAG actual en italiano todos los SLM fallan mucho, y solo Qwen responde en italiano.
