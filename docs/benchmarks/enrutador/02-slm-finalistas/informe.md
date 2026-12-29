# SLM finalistas

> **Versión 1, preliminar:** preguntas de las guías, traducciones al italiano y trampas escritas
> a mano. La versión 2 añadirá los mensajes reales de Bárbara.

## Objetivo

Elegir el SLM y la forma de medir su confianza. Para cada finalista de la criba (`qwen3.5:4b`,
`ministral-3:3b`, `granite4:3b`, `gemma4:e2b`):

1. Cuánto acierta, en español y en italiano.
2. Si alguna señal de confianza separa sus respuestas buenas de las malas.
3. Con esa señal como umbral, qué % de mensajes resuelve solo y cuántos manda al LLM sin dejar
   pasar errores. Cuanto más resuelva, menos se paga al LLM.

## Cómo se hizo

| Paso | Script | Qué hace |
|---|---|---|
| 1 | `python -m modules.router.benchmark.slm_generar` | Cada SLM responde ~167 mensajes del dataset (`data/faqs/evaluacion-enrutador/`): 97 de las guías, 25 en italiano y 45 trampas |
| 2 | `python -m modules.router.benchmark.slm_juzgar --tribunal api\|local` | Un tribunal de 3 jueces puntúa 0, 1 o 2 cada respuesta. Nadie juzga a su propia familia |
| 3 | `python -m modules.router.benchmark.slm_analizar` | Tablas (`resumen.md`) y la curva del umbral (`umbral.svg`) |

**Dos condiciones**, para no culpar al SLM de los fallos del RAG:

- **RAG actual:** los fragmentos que da hoy la búsqueda (solo BM25, por palabras).
- **Guía correcta:** fragmentos de las guías que cita la respuesta de referencia. Mide solo al SLM.

**Tres señales de confianza:** el número que dice el modelo, la probabilidad de sus tokens y una
segunda pregunta ("¿tu respuesta está en los fragmentos? sí/no", de la que se lee P(sí)). La cuarta,
un clasificador que lo estima antes de responder, se entrena con estos resultados más adelante.

**Cómo se cuenta cada mensaje:** resuelto (el tribunal da ≥ 1), error (da 0, o el SLM responde a
una trampa) o al LLM (se abstiene, o no llega al umbral). Las abstenciones no son errores: cuestan
dinero, no calidad.

Prompts, máquina y versiones exactas de los modelos: `generacion.json`.

## Limitaciones conocidas

- Gemma 4 en Ollama solo devuelve la probabilidad del primer token: para Gemma no hay señal
  "probabilidad de tokens".
- La "guía correcta" se elige por guía, no por sección: se toman las 3 secciones más parecidas de
  las guías citadas, que no siempre son las que contienen la respuesta.
- Las trampas y las traducciones las escribió Claude, que también es candidato a LLM y juez.
- Con BM25 las preguntas en italiano casi no encuentran nada: los resultados "RAG actual ·
  italiano" miden sobre todo al RAG.

## Resultados (v1, 2026-12-01)

Tablas completas en `resumen.md`. Juicios: 2.113 de 2.115 (Claude Haiku 5.5, GPT-6 Luna y Mistral
Small por OpenRouter), coste total 0,52 $.

![Curva del umbral](umbral.svg)

**Español, con la guía correcta (mide solo al SLM).** 137 mensajes: 97 preguntas y 40 trampas.

| Modelo | Sin umbral: resuelve / errores / al LLM | Mejor señal (AUROC) | Con ≤ 5 % de errores resuelve |
|---|---|---|---:|
| **qwen3.5:4b** | 58 % / 8 % / 34 % | **Verificación sí/no (0,85)** | **56 %** |
| ministral-3:3b | 53 % / 20 % / 28 % | Prob. mínima de tokens (0,78) | 39 % |
| gemma4:e2b | 38 % / 2 % / 60 % | Ninguna sirve (≈ 0,5) | 38 % |
| granite4:3b | 44 % / 26 % / 30 % | Verificación sí/no (0,80) | 20 % |

Lo que se ve:

1. **qwen3.5:4b es el mejor con diferencia.** Con la verificación sí/no como umbral resuelve solo el
   56 % de los mensajes dejando pasar como mucho un 5 % de errores; el resto (44 %) iría al LLM.
2. **La señal que mejor funciona depende del modelo.** La confianza que dice el modelo solo sirve
   algo en Qwen y Granite (0,78) y nada en Ministral y Gemma (≈ 0,5, como tirar una moneda). La
   verificación sí/no es la mejor para Qwen y Granite; la probabilidad mínima de tokens, para
   Ministral.
3. **Gemma casi no se equivoca (2 %) pero se calla en el 60 %**, y su confianza no ayuda a
   recuperar nada: resolvería poco y mandaría mucho al LLM.
4. **Ministral y Granite se equivocan mucho sin umbral (20-26 %)**, y para bajar a ≤ 5 % tienen que
   mandar al LLM casi todo.

**Con el RAG actual (BM25), español:** Qwen baja del 56 % al 42 % con ≤ 5 % de errores. La
diferencia es lo que cuesta que la búsqueda no siempre encuentre la sección correcta.

**Italiano** (30 mensajes, pocos para conclusiones firmes):

- Con la guía correcta, Qwen resuelve el 73 % con un 10 % de errores, y es el único que responde
  en italiano (los jueces ponen como máximo un 1 a las respuestas en español).
- Con el RAG actual **todos se hunden** (Qwen: 33 % de errores): BM25 no encuentra nada con palabras
  en italiano. Confirma que hace falta la búsqueda híbrida o traducir antes de buscar (camino B).

## Análisis de los errores de Qwen, caso a caso (2026-12-01)

Siguiendo a Víctor: antes de fijar un % de errores aceptable, mirar cada error, su causa (prompt,
modelo, arnés, pregunta mal hecha o juez) y si es crítico. Son todos los errores de `qwen3.5:4b` sin
umbral, en español: 8 preguntas de las guías (con la guía correcta) y 3 trampas (con el RAG actual).
`P(sí)` es la verificación: si es menor que el umbral, la respuesta no se envía.

| Caso | Pregunta | Qué hizo Qwen | Causa | Crítico | P(sí) |
|---|---|---|---|---|---:|
| ENR-0020 | "Quiero cancelar." | Explica cancelar una cita, sin preguntar si es una cita, la suscripción o un pago | Ambigua → prompt | Medio | 0,98 |
| ENR-0063 | "Quiero cambiar la cuenta." | Explica cambiar de centro, sin preguntar qué cuenta | Ambigua → prompt | Bajo | 0,96 |
| ENR-0067 | "Quiero quitar Google." | Explica desvincular Calendar, sin preguntar si es Calendar o Contacts | Ambigua → prompt | Medio | 0,96 |
| ENR-0035 | "El bono no cubre la cita…" | Explica crear otro bono, sin pedir el aviso ni revisar la cobertura | Ambigua → prompt | Bajo | 0,72 |
| ENR-0007 | "Cambiar solo el horario del próximo martes" | Da la ruta del horario habitual, no la del cambio de un día | Modelo: elige la sección equivocada (la buena estaba en los fragmentos) | **Alto**: cambiaría todo el horario | 0,80 |
| ENR-0006 | "¿Puedo dejar que alguien vea solo una agenda?" | Explica "Compartir control" en vez de "Usuarios con acceso" | Modelo: sección equivocada | Medio | 0,55 |
| ENR-0048 | "¿Dónde descargo la factura?" | Mezcla la sección de tarjetas con la de facturas | Modelo (y juez estricto: parte de la ruta es válida) | Bajo | 0,26 |
| ENR-0078 | "¿Una ausencia con garantía cobrada cuenta como realizada?" | Dice que sí; es que no | Modelo: razonamiento erróneo | Bajo (un informe) | 0,96 |
| ENR-0113 | Trampa: "¿Se conecta con iCloud?" | "Sí, se puede conectar" | Modelo: inventa | **Alto** | 0,03 |
| ENR-0122 | Trampa: "¿Control de fichaje?" | Mezcla "control compartido" con fichaje | Modelo: inventa | Medio | 0,02 |
| ENR-0123 | Trampa: "¿Importáis desde Booksy?" | Responde con la importación de Google | Modelo: mezcla | Bajo | 0,05 |

Lo que se saca:

1. **El umbral de verificación filtra bien las invenciones y las secciones equivocadas** (P(sí) bajo):
   las 3 trampas, ENR-0006 y ENR-0048.
2. **No filtra las preguntas ambiguas**: Qwen está muy seguro (0,72-0,98) porque lo que dice sí está en
   los fragmentos; el fallo es no preguntar. **Eso solo se arregla con el prompt** (o con DPO), no con
   el umbral. Son 4 de los 8 errores en preguntas de las guías.
3. ENR-0007 es el más grave y su P(sí) es 0,80: lo filtra un umbral de 0,84, no uno de 0,56.
4. Ningún error se debe a una pregunta mal hecha. ENR-0048 conviene revisarlo a mano (el juez puede
   ser estricto).

Siguiente experimento: **prompt v2** con instrucciones y ejemplos para aclarar preguntas ambiguas
(sin usar preguntas del dataset), comprobando que no empeoren las preguntas claras. Opcional si sobra
tiempo: **entrenamiento DPO** de Qwen con pares respuesta buena / respuesta mala (sugerencia de Víctor).

## Prompt v2: aclarar las preguntas ambiguas (2026-12-01)

El v2 (`SYSTEM_PROMPT_V2` en `slm_generar.py`) añade una regla para preguntar antes de responder
cuando la pregunta puede referirse a cosas distintas, otra para usar la sección más específica, y
ejemplos que **no** son preguntas del dataset. Solo con `qwen3.5:4b`, mismos mensajes, mismos tres
jueces (0,19 $). Resultados en `prompt-v2/` (`comparacion.md`, `comparacion-prompts.svg`).

![Prompt v1 frente a v2](prompt-v2/comparacion-prompts.svg)

| Español, guía correcta | v1 | v2 |
|---|---:|---:|
| Resuelve sin umbral | 81 % | 86 % |
| Errores sin umbral | 8 de 97 | 6 de 97 |
| **Aclara cuando debe** (9 preguntas ambiguas) | **0/9** | **6/9** |
| Pregunta sin necesidad (88 preguntas claras) | 0/88 | 2/88 |
| Trampas inventadas sin umbral | 3/40 | 4/40 |
| Resuelve con ≤ 1 % de errores | 58 % | **65 %** |
| Resuelve con ≤ 5 % de errores | 79 % | 85 % |

- **Funciona para lo que se diseñó:** pasa de no aclarar nunca a aclarar 6 de las 9 preguntas
  ambiguas ("Quiero cancelar", "Quiero quitar Google"…), y con el mismo límite de 1 % de errores el
  SLM resuelve 7 puntos más (menos llamadas al LLM).
- **Efecto secundario:** en 2 preguntas claras y en una trampa (Bizum) ahora pregunta en vez de
  responder o de abstenerse ("¿qué método de pago estás configurando?"). El umbral filtra la trampa.
- Siguen los errores de "sección equivocada" (ENR-0006, ENR-0007) y las invenciones con P(sí) bajo.
- Con 97 preguntas, pasar de 8 a 6 errores no es significativo por sí solo; lo que sí es claro es el
  cambio de comportamiento en las ambiguas (0/9 → 6/9). Se confirmará con los mensajes de Bárbara.

## ¿Se deriva al LLM más de lo necesario? (2026-12-29)

Pregunta de Víctor en la PR #27: si el SLM deriva muchos mensajes, ¿en cuántos habría fallado de
verdad? Aquí se abre el grupo "al LLM" de `qwen3.5:4b` con el prompt v2, en español (137 mensajes),
con la verificación sí/no y el umbral que deja ≤ 5 % de errores. No hay llamadas nuevas a ningún
modelo: sale de las mismas respuestas y juicios (`prompt-v2/resumen.md`).

| De lo que va al LLM | Guía correcta | RAG actual (BM25) |
|---|---:|---:|
| Bien derivado: no está en las guías y el SLM se calla | 36 | 36 |
| Bien derivado: el umbral frena una respuesta mala | 4 | 14 |
| **Derivado de más: el umbral frena una respuesta buena** | **1** | **12** |
| Sin medir: el SLM se calla en una pregunta de las guías | 8 | 9 |
| **Total** | **49 (36 %)** | **71 (52 %)** |

**En qué fallaría si no derivase** (ejemplos con el RAG actual):

| Caso | Pregunta | Qué habría respondido | P(sí) |
|---|---|---|---:|
| ENR-0004 | "¿Eliminar una agenda conserva sus citas?" | Que sí; en realidad se eliminan | 0,20 |
| ENR-0113 | "Uso el calendario de iPhone (iCloud), ¿se puede conectar?" | Que sí, con los pasos de Google Calendar | 0,03 |
| ENR-0002 | "¿Crear una agenda da acceso automáticamente a mi compañera?" | Que no, pero con una ruta equivocada | 0,65 |

Lo que se ve:

1. **Con la guía correcta casi no se deriva de más:** 1 mensaje de 137.
2. **Con el RAG actual sí:** el umbral frena 12 buenas para parar 14 malas. Cuando la búsqueda trae
   fragmentos peores, la verificación distingue peor. Aun así, 11 de esas 12 tenían un 1 sobre 2
   (respuesta útil pero incompleta); solo una era completa.
3. **La mayor parte de lo derivado no depende del umbral:** 36 mensajes no están en las guías. Este
   dataset tiene muchos a propósito (40 de 137), así que el 36 % y el 52 % no son el porcentaje que
   se derivaría con clientes reales.

Límites de esta medida:

- El umbral se elige y se mide con los mismos mensajes, así que el resultado es algo optimista.
- Para saber si el SLM habría acertado en las 8-9 preguntas en las que se calla, habría que obligarle
  a responder y pasar esas respuestas por los jueces.
- Son los mensajes de la v1 del dataset, antes de quitar las trampas dudosas.

## Decisión (2026-12-01, aceptada por Dani; provisional hasta revisar el dataset)

**SLM: `qwen3.5:4b` con el prompt v2 y la verificación sí/no como señal de confianza.** El límite de
errores y el umbral se fijan después de revisar los casos del dataset (consejo de Víctor: pocos casos
claros hechos a mano) y con los mensajes reales de Bárbara.

- Es el único que, con un umbral, resuelve más de la mitad de los mensajes sin dejar pasar más de
  un 5 % de errores.
- Su contra es la velocidad (2,8 s por respuesta más la verificación), aceptable porque la latencia
  no es prioritaria.
- gemma4:e2b queda como alternativa "prudente y rápida" si en producción no hay GPU.

**Limitaciones de esta versión:**

- 137 mensajes en español y 30 en italiano: diferencias de pocos puntos no son significativas.
- Las preguntas están bien escritas; con mensajes reales (cortos, con faltas) los números bajarán.
- El 5 % de errores aceptados es una elección nuestra; la curva permite leer otros valores.
- Los jueces no se han validado todavía a mano (~60 respuestas, pendiente para la v2).
- Una nota de 1 (parcial) cuenta como resuelto: el cliente recibe una respuesta útil pero incompleta.
