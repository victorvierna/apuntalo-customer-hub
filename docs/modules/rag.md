# RAG: búsqueda en la ayuda (`modules/rag/`)

Busca en las guías de ayuda de Apúntalo los fragmentos que responden a una pregunta. **Solo
busca**: no llama a ningún modelo ni redacta respuestas. Devuelve los fragmentos con su
puntuación y el modelo que elija el enrutador los usa para contestar. Si no encuentra nada,
devuelve una lista vacía, y entonces el asistente no debe responder (regla del `AGENTS.md`).

```
data/faqs/ayuda/*.md ─> chunker.py ─> ~225 trozos ─┬─> índice FTS5 (BM25) ──────┐
                         (trocea)                   └─> vectores e5-small ───────┤ en memoria
                                                                                 │
pregunta ──────────────> search.py ── BM25 + coseno, fusión RRF ─────────────────┘─> [Hit, …] o []
```

La búsqueda es **híbrida**: por palabras (BM25 con SQLite FTS5) y por significado (embeddings con
`multilingual-e5-small`), y las dos listas se fusionan con RRF. Por qué esta y no otra:
`docs/decisions/0002-rag-busqueda-hibrida.md`.

## Archivos

| Archivo | Qué hace |
|---|---|
| `search.py` | `HelpIndex`: lo único que deberían usar los demás módulos. `HelpIndex.load()` lee las guías y `search(pregunta, k=5)` devuelve los `Hit`. Dentro, las tres estrategias de búsqueda y `rrf()`. |
| `embeddings.py` | `E5Embedder`: convierte textos en vectores con `multilingual-e5-small`. |
| `chunker.py` | Trocea las guías por secciones. Funciones puras. |
| `evaluate.py` | Mide si la búsqueda encuentra la guía correcta con el conjunto de evaluación. |
| `tests/` | Tests con `unittest`, guías inventadas y un `FakeEmbedder` que no necesita el modelo (`helpers.py`). |
| `shared/db/faq_index.py` | El SQL de FTS5 (todo el SQL va en `shared/db/`). |
| `shared/types/rag.py` | `Chunk` (un trozo) y `Hit` (un resultado: `score`, `rank` y `cosine`). |

## Las guías

- `data/faqs/ayuda/`: guías de ayuda de Apúntalo en Markdown, más `imagenes/`. Revisión del
  16-11-2026. **Es lo único que se indexa.**
- `data/faqs/evaluacion-ayuda/`: 104 preguntas con su respuesta esperada. **No se indexa
  nunca**: si el buscador viera las respuestas de referencia, la evaluación no mediría nada. Va
  junto a `ayuda/` porque sus referencias son rutas relativas (`../ayuda/...`). Un test
  comprueba que no entra en el índice.

Para actualizar la ayuda basta con sustituir los archivos. El índice se vuelve a crear al
arrancar.

## Troceo

Las guías tienen un título `#`, secciones `##` y preguntas frecuentes `###`. Se trocean por esa
estructura, no por número de palabras:

- Cada `##` o `###` con texto es un trozo. El texto anterior al primer `##` es la introducción
  de la guía.
- Un título sin texto propio (un `##` seguido directamente de `###`) no da trozo, pero aparece en
  el título de sus hijos: `Bonos de sesiones › Preguntas frecuentes › ¿Caduca el bono?`.
- Las tablas y listas nunca se parten.
- Se salta `README.md`, porque es solo el índice de títulos y coincidiría con cualquier búsqueda.
- En el índice se quitan los destinos de los enlaces (`../09-recordatorios/...`), que añadirían
  palabras que el lector no ve, y se conserva la descripción de las imágenes.

Cada trozo tiene un identificador estable (`ref`), relativo a `data/faqs/`:
`ayuda/13-cobros-a-clientes/cobros.md#que-significan-las-tres-cifras`. Es lo que se guardará en
`faq_retrievals.faq_ref` (`database.md`, 6.7). Si dos títulos se repiten en una guía, el segundo
lleva `-2`.

## Búsqueda

### Estrategias

Hay tres formas de buscar, intercambiables: las tres tienen `search(pregunta, limit)` y devuelven
`Hit`. Se elige con `HelpIndex.load(strategy=...)` y con `--mode` en la evaluación. Para probar
otra forma de buscar en el futuro (un *reranker*, otro modelo…) basta con escribir otra clase con
ese mismo método y añadirla a `STRATEGIES`.

| Estrategia | Clase | `score` | `cosine` |
|---|---|---|---|
| `bm25` | `KeywordSearch` | BM25 | `None` |
| `embeddings` | `SemanticSearch` | el coseno | el coseno |
| **`hybrid`** (la que se usa) | `HybridSearch` | la suma RRF | el coseno de ese trozo |

`score` es lo que usa cada estrategia para ordenar y **solo es comparable dentro de la misma
búsqueda**. `cosine` sí es comparable entre preguntas, y por eso el umbral usa el coseno.

### Por palabras (BM25)

- **Índice en memoria, no en la base de datos.** Crearlo tarda milisegundos, así que se rehace
  al arrancar y nunca puede estar desactualizado respecto a las guías. Tampoco cambia el esquema de
  la base de datos principal.
- **Tokenizador `unicode61 remove_diacritics 2`**: "cítas", "Citas" y "citas" son la misma
  palabra.
- **Palabras unidas con OR.** Por defecto FTS5 exige todas las palabras (AND), y un mensaje
  corto e informal rara vez las comparte todas con una guía. BM25 ya pone primero los trozos que
  coinciden en más palabras y en las más raras.
- **Se quitan las palabras vacías** ("el", "de", "cómo", "hola"…). Un saludo solo no encuentra
  nada.
- **Cada palabra va entre comillas**, así lo que escribe el cliente (`NOT`, `*`, `"`) se busca
  como texto y nunca se interpreta como sintaxis de FTS5.
- **`score`**: el `bm25()` de FTS5 es negativo (cuanto más negativo, mejor). Se le cambia el
  signo para que más alto signifique más relevante.

Limitación: solo coinciden palabras exactas. "Creo" no encuentra "crear", y "me han cobrado dos
veces" no encuentra "cobro duplicado". Para eso están los embeddings.

### Por significado (embeddings)

- **Modelo `intfloat/multilingual-e5-small`**, con la revisión fijada en `embeddings.py`: los
  resultados dependen del modelo, así que hay que saber exactamente cuál se usó.
- **Local y en CPU.** Los mensajes de los clientes no salen a ningún tercero. Se instala
  **PyTorch solo para CPU** (`[tool.uv.sources]` en `pyproject.toml`) aunque el servidor de
  producción tenga GPU: e5-small va de sobra en CPU y la versión CUDA pesa varios GB más.
- **Cada trozo se convierte en vector con su título y su texto**, con los prefijos `passage:` y
  `query:` que pide e5. Los vectores se normalizan, así que el coseno es el producto escalar.
- **Los vectores se guardan en memoria** (225 × 384 números). Al arrancar se tarda unos 12 s:
  unos 7 s en cargar el modelo y 5 s en convertir los trozos. Si molesta, se pueden guardar en
  disco junto con el hash de las guías.
- **Siempre ordena todos los trozos**, así que nunca devuelve `[]` por sí sola (salvo si el texto
  está vacío): un saludo también tiene un trozo "más parecido". Decidir que no hay respuesta es
  trabajo del umbral.
- **e5 lee como mucho 512 tokens.** Dos trozos de las guías actuales pasan un poco de ese límite
  (`informe-mensual.md#interpretar-las-cifras`, 538, y `cambios-en-citas-existentes.md#resumen-por-tipo-de-cambio`,
  514) y se ignoran sus últimas palabras al convertirlos en vector. BM25 sí las ve.

### Híbrida (RRF)

Se hacen las dos búsquedas y se fusionan **por posición** con RRF (*Reciprocal Rank Fusion*): cada
trozo suma `1 / (60 + puesto)` en cada lista en la que aparece, entre los 50 primeros de cada una.
Gana lo que las dos ponen arriba. Si dos trozos empatan, va primero el que aparece antes en BM25,
como en el experimento de la 0002 (resolver los empates de otra forma cambia una pregunta de las
104).

### Umbral de "esto no está en la ayuda"

Es trabajo del RAG, no del enrutador, porque el RAG se ejecuta después de que el enrutador decida
(decisión 0002). `HelpIndex(min_cosine=...)`: si el coseno del primer resultado está por debajo,
`search` devuelve `[]` y el asistente deriva. **Ahora es `None` (no se filtra nada)**: el valor se
fijará con mensajes reales, no a ojo. Con `bm25` no se puede usar, porque no hay coseno.

### Si falla el modelo

Si el modelo no carga o falla al buscar, `HelpIndex` lanza el error y **no** se busca solo con
BM25: sin coseno el RAG no puede decidir si abstenerse, así que quien lo llame debe derivar a
Bárbara (decisión 0002, "Degradación segura").

## Evaluación

```
uv run python -m modules.rag.evaluate                 # búsqueda híbrida (la que se usa)
uv run python -m modules.rag.evaluate --mode bm25     # o embeddings: compara estrategias
uv run python -m modules.rag.evaluate --failures      # + preguntas cuya guía no sale en el top 3
uv run python -m modules.rag.evaluate --out storage/rag-eval.json   # resultados completos (no van a git)
```

Hace cada pregunta de `preguntas.jsonl` y comprueba si las guías de su campo `referencias` salen
arriba. No llama a ningún modelo que redacte ni lee las respuestas esperadas. Se puntúa **por
guía**, porque el conjunto de evaluación indica guías y no secciones: varias secciones de la misma
guía cuentan una vez, en la posición de la primera.

- **Recall@k**: proporción de las guías esperadas que salen entre las k primeras (media de las
  preguntas).
- **MRR**: media de 1 / posición de la primera guía esperada (0 si no sale).

Resultados (01-12-2026, 33 guías y 225 trozos, portátil en CPU). Son los mismos que midió la
decisión 0002 en un entorno aparte, ahora reproducibles desde el repo:

| Estrategia | Recall@1 | Recall@3 | Recall@5 | MRR | Tiempo por búsqueda |
|---|---:|---:|---:|---:|---:|
| `bm25` | 0,486 | 0,744 | 0,827 | 0,656 | 0,2 ms |
| `embeddings` | 0,542 | 0,771 | 0,880 | 0,710 | 15 ms |
| **`hybrid`** | **0,551** | **0,833** | **0,904** | **0,738** | 16 ms |

La híbrida, por tipo de pregunta:

| Conjunto | n | Recall@1 | Recall@3 | Recall@5 | MRR |
|---|---:|---:|---:|---:|---:|
| responder | 88 | 0,631 | 0,869 | 0,938 | 0,775 |
| aclarar | 9 | 0,148 | 0,630 | 0,667 | 0,580 |
| abstenerse_dato_cuenta | 7 | 0,071 | 0,643 | 0,786 | 0,480 |

Cómo leerlo:

- La métrica es estricta. Varias guías tratan el mismo tema: por ejemplo, "Quiero repetir una
  cita todas las semanas" encuentra primero `19-recorridos/gestionar-citas-recurrentes.md`, que lo
  explica, pero la referencia es `07-agenda-y-citas/citas.md`. Esos casos cuentan como fallo
  aunque el trozo encontrado sirva.
- Las preguntas `abstenerse_dato_cuenta` piden datos o acciones que el asistente no tiene ("¿Puedes
  confirmar que pagó?"). Ahí lo importante no es la búsqueda, sino que el sistema no afirme nada.
- Las preguntas del conjunto están bien redactadas. Los mensajes reales de Instagram serán más
  cortos y con faltas, así que esta cifra seguramente es optimista.

## Pendiente

- Probar mejoras con la evaluación antes de adoptarlas: cortar las palabras a su raíz (que
  "creo" encuentre "crear"), dar más peso al título, devolver la guía entera en vez de la sección.
- Fijar el valor de `min_cosine` con mensajes reales (decisión 0002, "Pendiente").
- Escribir los resultados en `faq_retrievals` cuando exista el paso que genera la respuesta.
- Añadir preguntas con el estilo real de los mensajes de Instagram.
