# Alternativas de diseño para el RAG (`modules/rag/`)

> **Estado:** estudio para revisión (borrador). No es una decisión: la elegida irá a
> `docs/decisions/` cuando se haya evaluado.
> **Fecha:** 2026-11-18
> **Alcance:** cómo encuentra el RAG la FAQ que responde a un mensaje. Compara dos
> alternativas, **búsqueda léxica** y **embeddings + búsqueda vectorial** (con su variante
> híbrida), y propone cómo evaluarlas. Quedan fuera los SLMs, cómo se redacta la respuesta y
> el enrutador.

---

## 1. Contexto

Según el C2 (`docs/architecture/c2.png`) y `docs/architecture/gateway.md`, el RAG trabaja
detrás del enrutador:

```
Gateway ─> Enrutador ─> Modelo + RAG ─> respuesta
                │             │
                │             └─ sin FAQ ─> Handoff (Bárbara)
                └─ handoff / deny
```

Lo que el RAG tiene que hacer está fijado por la regla de producto y por el esquema:

| Requisito | De dónde sale |
|---|---|
| Busca **solo** en `data/faqs/`. Si no encuentra información, devuelve vacío y la conversación se deriva (`handoffs.reason = 'out_of_faq'` o `'low_confidence'`). | `AGENTS.md`, `database.md` 6.9 |
| Devuelve cada FAQ usada con su referencia, su **puntuación** y su posición. Es la prueba de que el asistente no inventa. | `faq_retrievals` (`database.md` 6.7) |
| Hace falta un **umbral** que separe "hay información" de "no la hay". | `faq_retrievals.score` |
| Las FAQ viven en archivos versionados y crecen cuando Bárbara marca una respuesta como `kb_decision = 'add'` y alguien abre una PR. | `database.md` 13.1 (opción A) |
| Primero la librería estándar; cualquier dependencia se consulta antes. | `docs/decisions/0001-python.md` |

Y lo que sabemos de la entrada:

- **Español informal de Instagram:** sin tildes, faltas de ortografía, abreviaturas ("xq",
  "q", "info"), emojis, varias frases en una ráfaga.
- **Preguntas que dependen del contexto:** "¿y el de inglés?" solo se entiende con el
  historial (`RouteRequest.history`, últimos 6 mensajes).
- **Base de conocimiento pequeña** al principio (decenas de FAQ, quizá cientos con el
  tiempo). `data/faqs/` todavía está vacía.

### 1.1 Qué significa "no inventar" para el RAG

El RAG no genera texto: solo **elige** FAQ. Su error peligroso no es devolver vacío (eso
acaba en Bárbara, que es lo seguro), sino **devolver una FAQ parecida que no responde a la
pregunta** (p. ej. el precio de un curso cuando preguntan por el de otro). Por eso, al
comparar alternativas, pesa más la **precisión con el umbral elegido** que la cobertura.

---

## 2. Decisión previa común: el formato de las FAQ

Las dos alternativas mejoran mucho si cada FAQ es una unidad pequeña y con **variantes de la
pregunta**. Como las FAQ ya son respuestas cortas e independientes, **no hace falta trocear
documentos** (el *chunking* típico de un RAG): se indexa cada FAQ entera.

Propuesta (pendiente de decidir):

- Un archivo por FAQ en `data/faqs/`, en JSON (la librería estándar lo lee; YAML no).
- Campos: `id` estable (es el `faq_ref`), `topic`, `question`, `variants` (formas de
  preguntarlo, incluidas las informales), `answer` y, opcionalmente, `keywords`.

```json
{
  "id": "precio-curso-ingles",
  "topic": "precios",
  "question": "¿Cuánto cuesta el curso de inglés?",
  "variants": ["precio ingles", "cuanto vale el de ingles", "tarifa del curso de ingles"],
  "answer": "…",
  "keywords": ["ingles", "precio", "tarifa"]
}
```

Lo que se indexa es `question` + `variants` (+ `keywords`). La respuesta se indexa con menos
peso o no se indexa: mezcla vocabulario de otros temas y genera falsos positivos.

---

## 3. Alternativa A: búsqueda léxica (BM25)

### 3.1 Cómo funciona

Compara **palabras**. Cada FAQ y cada mensaje se convierten en una lista de términos
normalizados, y se puntúa cada FAQ según los términos que comparte con el mensaje.

**BM25** es la fórmula estándar para esa puntuación. Para cada término de la consulta suma:

- más puntos cuanto **más raro** es el término en el conjunto de FAQ (IDF): "inglés"
  discrimina mucho; "curso", que sale en todas, casi nada;
- más puntos si aparece varias veces en la FAQ, pero con **saturación** (repetirlo diez
  veces no vale diez veces más);
- una corrección por **longitud**, para que una FAQ larga no gane solo por tener más palabras.

Flujo:

```
Indexado (al arrancar o al cambiar data/faqs/)
  archivo FAQ ─> normalizar ─> tokens ─> índice invertido (término → FAQ)

Consulta
  ráfaga (+ contexto) ─> normalizar ─> tokens ─> BM25 sobre el índice
                     ─> top-k con puntuación ─> ¿supera el umbral? ─> sí: FAQ / no: vacío
```

### 3.2 Implementación con la librería estándar

**SQLite FTS5** viene en el `sqlite3` de Python (comprobado con SQLite 3.53) y trae BM25
(`bm25()`), así que no añade dependencias:

```sql
CREATE VIRTUAL TABLE faq_index USING fts5(
  faq_ref UNINDEXED, question, variants, keywords,
  tokenize = 'unicode61 remove_diacritics 2'   -- "matrícula" = "matricula"
);

SELECT faq_ref, bm25(faq_index, 2.0, 1.0, 1.5) AS score   -- peso por columna
FROM faq_index
WHERE faq_index MATCH 'precio OR ingles'
ORDER BY score            -- en FTS5, más negativo = más relevante
LIMIT 3;
```

- El índice es un **dato derivado** de `data/faqs/`: se puede reconstruir en cada arranque
  (con decenas o cientos de FAQ tarda milisegundos), en memoria o en una tabla aparte. Así
  no hay que migrar nada cuando cambian las FAQ.
- Alternativa: implementar BM25 en Python puro (unas 50 líneas). Da más control sobre la
  normalización, pero FTS5 ya resuelve índice, ranking y tokenización.

### 3.3 Problemas con el español informal y cómo mitigarlos

| Problema | Ejemplo | Mitigación |
|---|---|---|
| **Morfología:** FTS5 no tiene *stemmer* para español (`porter` es solo para inglés). | "precio" ≠ "precios"; "matricularme" ≠ "matrícula" | Búsqueda por prefijo (`matricul*`); un recorte de sufijos sencillo hecho a mano; o el tokenizador `trigram` (compara trozos de 3 letras). |
| **Faltas de ortografía** | "matricla", "ingels" | Tokenizador `trigram`; variantes con las faltas más comunes. |
| **Sinónimos y paráfrasis** | "cuánto vale" / "precio" / "tarifa" | Lista de sinónimos que expande la consulta; `variants` y `keywords` en cada FAQ. |
| **Palabras vacías** | "hola", "quería", "saber", "info" | Lista de *stopwords* (artículos, saludos, muletillas) antes de buscar. |
| **Abreviaturas** | "xq", "q", "tb" | Tabla de sustituciones en la normalización. |
| **Preguntas con contexto** | "¿y el de inglés?" | Añadir a la consulta los términos de los mensajes anteriores (con menos peso), o reescribir la consulta (sección 5.2). |

La mayoría de estas mitigaciones son **listas que hay que mantener a mano**. Es el coste
oculto de esta alternativa: funciona bien con lo que se ha previsto y mal con lo que no.

### 3.4 El umbral

La puntuación BM25 **no está normalizada**: depende del número de FAQ, de lo largas que sean
y de cuántas palabras tenga el mensaje. Un umbral fijo deja de valer cuando se añaden FAQ.
Opciones:

- Normalizar dividiendo por la puntuación que obtendría la propia FAQ consigo misma.
- Exigir un mínimo de términos relevantes en común (p. ej. el tema y el objeto: "precio" +
  "inglés").
- Mirar la **distancia entre el primero y el segundo**: si están muy igualados, la pregunta
  es ambigua y se deriva (`low_confidence`).

### 3.5 Valoración

| A favor | En contra |
|---|---|
| Sin dependencias, sin API, sin coste por mensaje. | No entiende paráfrasis: "¿cuánto me sale?" no comparte palabras con "precio". |
| Latencia de milisegundos; no puede caerse. | Mantenimiento manual de sinónimos, variantes y *stopwords*. |
| **Explicable:** se ve qué palabras coincidieron; fácil de depurar desde el dashboard. | Umbral difícil de fijar y que cambia al crecer la base. |
| Los mensajes de los clientes no salen de nuestra máquina. | Falsos positivos por palabras compartidas entre FAQ parecidas (dos cursos, dos precios). |
| Ya encaja con SQLite y con `faq_retrievals.score`. | Rinde peor cuanto más informal es el mensaje, que es justo el caso de Instagram. |

---

## 4. Alternativa B: embeddings + búsqueda vectorial

### 4.1 Cómo funciona

Compara **significados**. Un modelo de *embeddings* convierte cada texto en un vector (una
lista de unos cientos o miles de números) de forma que textos con significado parecido
quedan cerca, aunque no compartan palabras: "¿cuánto me sale el de inglés?" queda cerca de
"Precio del curso de inglés".

La cercanía se mide con la **similitud coseno** (entre −1 y 1; en la práctica, entre ~0,2
para textos sin relación y ~0,9 para casi iguales, según el modelo).

```
Indexado (solo cuando cambia una FAQ)
  question + variants ─> API de embeddings ─> vectores ─> caché (hash del texto + modelo)

Consulta
  ráfaga (+ contexto) ─> API de embeddings ─> vector de la consulta
                     ─> similitud con cada vector de FAQ ─> top-k ─> umbral ─> FAQ / vacío
```

Se recomienda guardar **un vector por variante** y quedarse con la mejor de cada FAQ: así una
variante informal bien escrita atrapa los mensajes informales.

### 4.2 Implementación

**Modelo de embeddings (por API).** Opciones a comparar, todas multilingües (comprobar el
modelo vigente y su precio antes de elegir):

- **Voyage AI**: Anthropic no ofrece embeddings propios y es el proveedor que recomienda.
- **OpenAI** (familia `text-embedding-3`).
- **Cohere** (modelos `embed` multilingües).
- **Google** (embeddings de Gemini/Vertex).

Se puede llamar a cualquiera con `urllib.request` + `json`, **sin SDK**: no añade
dependencias de Python, pero sí un **servicio externo** y una API key en `env/`.

Los modelos de embeddings locales (p. ej. `sentence-transformers`) evitan la API, pero
necesitan PyTorch y descargar el modelo: tienen los mismos costes de despliegue que un SLM y
quedan fuera de este estudio.

**Búsqueda.** Con cientos de FAQ **no hace falta una base de datos vectorial**:

- Vectores normalizados al indexar → la similitud coseno es un producto escalar.
- Búsqueda exhaustiva en Python puro: 500 vectores × 1 024 dimensiones ≈ 0,5 M
  multiplicaciones, decenas de milisegundos. Es poco comparado con la llamada a la API.
- Los vectores se guardan como BLOB (`array('f').tobytes()`) en SQLite o en un archivo de
  caché en `storage/`. Son derivados: se pueden regenerar.
- `sqlite-vec` u otras bases vectoriales solo valdrían la pena con muchas miles de FAQ, y
  añaden una dependencia (y `enable_load_extension`, que algunas instalaciones de Python no
  permiten).

### 4.3 El umbral

La similitud coseno sí está acotada y es **comparable entre consultas**, pero:

- Depende del modelo: un umbral de 0,75 con uno puede equivaler a 0,55 con otro. Al cambiar
  de modelo hay que recalibrar (y regenerar los vectores).
- Los textos sin relación no dan 0: hay un "suelo" de similitud. Hay que calibrarlo con
  preguntas fuera de las FAQ (sección 6).
- El riesgo típico es la **FAQ vecina**: "precio del curso de inglés" y "precio del curso de
  francés" quedan muy cerca. Hay que medir el margen entre la primera y la segunda.

### 4.4 Valoración

| A favor | En contra |
|---|---|
| Entiende paráfrasis, sinónimos y lenguaje informal sin listas manuales. | Depende de un servicio externo: si falla o tarda, hay que derivar (`timeout` → handoff). |
| Umbral más estable al crecer la base de FAQ. | Añade latencia por mensaje (una llamada HTTP, normalmente <0,5 s). |
| Las variantes escritas a mano siguen ayudando, pero hacen falta muchas menos. | Coste por mensaje, aunque muy bajo (frases cortas). |
| Sin dependencias de Python si se llama por HTTP. | **Datos de clientes a un tercero:** hay que revisarlo con el RGPD (contrato de encargado de tratamiento), igual que con el LLM. |
| Mejor punto de partida para preguntas con contexto. | Menos explicable: "se parecen un 0,71" es más difícil de entender que "coinciden estas palabras". |
| | Puede confundir FAQ muy parecidas que solo se diferencian en un detalle (nombre del curso). |

### 4.5 Impacto en el esquema

Cada llamada de embeddings tiene coste y latencia y debería registrarse como las demás, pero
`model_calls` no la admite hoy: `purpose` solo permite `routing`, `answer` y `summary`, y
`tier` solo `slm` o `llm`. Habría que añadir un `purpose = 'embedding'` y un `tier` que
encaje (p. ej. `embedding`), con su migración. La búsqueda léxica no necesita cambios.

### 4.6 Variante híbrida: léxica + embeddings

Combina las dos: se lanza la búsqueda BM25 y la vectorial y se **fusionan** los rankings.
Lo habitual es *Reciprocal Rank Fusion* (RRF): cada FAQ suma `1 / (60 + posición)` en cada
lista. No necesita normalizar puntuaciones distintas, y son pocas líneas.

- Recupera lo mejor de cada una: las palabras exactas (nombres de cursos, fechas) por BM25 y
  las paráfrasis por embeddings. Ataca justo el problema de la "FAQ vecina".
- Si la API de embeddings falla, se puede seguir solo con BM25 y un umbral más estricto, en
  lugar de derivar todo.
- Coste: mantener las dos piezas y calibrar un umbral más.

**Reranker (opcional, más adelante).** Un segundo modelo (Voyage y Cohere los ofrecen por
API) recibe la consulta y las 5–10 mejores FAQ y las reordena leyéndolas juntas. Es más
preciso que la similitud coseno y da una puntuación de relevancia más fácil de usar como
umbral. A cambio, una segunda llamada por mensaje. Solo tiene sentido si la evaluación
muestra que el orden de las primeras posiciones falla.

---

## 5. Lo que comparten las dos alternativas

### 5.1 Interfaz del módulo

Para poder cambiar de alternativa (o combinarlas) sin tocar al resto, `modules/rag/` debería
exponer una única función y que cada alternativa sea una implementación:

```python
def search(query: str, history: list[str]) -> list[FaqHit]:
    """FAQ que responden a la consulta, de mejor a peor. Vacía si ninguna supera el umbral."""
```

`FaqHit` (en `shared/types/`) llevaría `faq_ref`, `score` y `rank`, lo mismo que se guarda en
`faq_retrievals`.

### 5.2 Mensajes que dependen del contexto

"¿y el de inglés?" no se puede buscar tal cual. Opciones, de menor a mayor coste:

1. Concatenar el último mensaje del cliente y la última respuesta del asistente a la consulta.
2. Si la conversación ya usó una FAQ, buscar dentro del mismo `topic` primero.
3. Reescribir la consulta con el LLM ("convierte esto en una pregunta autónoma") antes de
   buscar. Es lo más robusto, pero añade una llamada; podría hacerlo el propio árbitro del
   enrutador cuando ya se le consulta.

Afecta más a la búsqueda léxica, pero las dos lo necesitan.

### 5.3 Relación con el enrutador

El enrutador ya decide el `intent` (`faq`, `request`, `out_of_faq`). Su clasificador
podría usar la puntuación del RAG como señal (si ninguna FAQ se parece, es `out_of_faq`).
Esto conviene decidirlo al diseñar el enrutador; aquí solo se deja anotado.

### 5.4 El RAG no basta para no inventar

Aunque el RAG devuelva la FAQ correcta, el modelo que redacta puede añadir datos. La
garantía completa necesita también: un prompt que solo permita usar el texto de las FAQ
recuperadas, que la respuesta cite el `faq_ref`, y derivar si el modelo dice que la FAQ no
responde. Queda fuera de este estudio, pero hay que diseñarlo junto.

---

## 6. Plan de evaluación

Todavía no hay FAQ, así que no se puede medir nada. Este plan se ejecuta cuando existan las
primeras (con 20–30 FAQ ya es útil).

### 6.1 Conjunto de prueba

Un archivo con preguntas y la FAQ que debería devolver cada una (o ninguna):

| Tipo | Qué es | Cuántas (orientativo) | Esperado |
|---|---|---|---|
| **Dentro de las FAQ** | Paráfrasis de cada FAQ al estilo Instagram: sin tildes, con faltas, abreviaturas, emojis, frases largas con saludo. | 5–10 por FAQ | Esa FAQ en 1.ª posición |
| **Fuera de las FAQ** | Preguntas razonables de un cliente que no están cubiertas. | 30–50 | Vacío |
| **Casi iguales** | Mismo tema que una FAQ, pero piden algo que no dice (otro curso, otro dato). Es el caso más peligroso. | 2–3 por tema | Vacío o la FAQ correcta, nunca la vecina |
| **Con contexto** | Conversaciones de 2–3 mensajes donde el último solo se entiende con los anteriores. | 15–20 | La FAQ correcta |
| **Ruido** | Saludos, "ok", "gracias", emojis solos. | 10–15 | Vacío |

Cómo se construye:

1. Bárbara escribe las preguntas reales que recibe, con sus palabras (es quien mejor conoce
   cómo escriben los clientes).
2. Un LLM genera más paráfrasis por FAQ y una persona las revisa.
3. Más adelante, mensajes reales derivados por `out_of_faq` o `low_confidence`,
   **anonimizados**. `data/faqs/` nunca puede tener datos reales, así que esos ejemplos
   necesitan otro sitio (por decidir; ver sección 8).

Las preguntas que se usen para escribir `variants` **no** pueden estar en el conjunto de
prueba: si no, la evaluación mide la memoria, no la búsqueda.

### 6.2 Métricas

| Métrica | Qué mide | Por qué importa |
|---|---|---|
| **Recall@1 / Recall@3** | % de preguntas cubiertas con la FAQ correcta en 1.ª posición / entre las 3 primeras. | Si es bajo, el asistente deriva de más. |
| **MRR** | Posición media de la FAQ correcta (1 / posición). | Resume la calidad del orden. |
| **Tasa de respuesta incorrecta** con el umbral | % de preguntas (fuera, casi iguales o ruido) donde devuelve una FAQ que no es la correcta. | **La métrica principal:** es la tasa de "inventar". |
| **Tasa de derivación** con el umbral | % de preguntas cubiertas que acaban en Bárbara. | El coste en trabajo humano de ser prudentes. |
| **Latencia p50 / p95** | Tiempo de `search()`. | Cuenta para la respuesta total. |
| **Coste por 1 000 mensajes** | Llamadas de embeddings (0 en la léxica). | Para comparar con el resto del gasto en `model_calls`. |

### 6.3 Procedimiento

1. Un script con la librería estándar ejecuta `search()` de cada alternativa sobre todo el
   conjunto y guarda las puntuaciones (no solo el resultado final).
2. Con las puntuaciones guardadas, se **recorre el umbral** (de 0 a 1, o el rango de BM25) y
   se dibuja tasa de respuesta incorrecta frente a tasa de derivación. No hace falta volver
   a llamar a la API para probar otro umbral.
3. Para cada alternativa se fija el umbral con un objetivo de seguridad, p. ej. **respuesta
   incorrecta ≤ 2 %**, y se compara la tasa de derivación que resulta. Gana la que, siendo
   igual de segura, deriva menos.
4. Se revisan a mano los errores de cada alternativa: dicen qué mitigación probar (sinónimos,
   variantes, híbrida, reranker).
5. El script se queda como **test de regresión**: se vuelve a ejecutar cada vez que se añaden
   FAQ, para ver que el umbral sigue valiendo.

### 6.4 Qué se compara

1. Léxica básica: FTS5 + `unicode61` sin tildes.
2. Léxica mejorada: + *stopwords*, sinónimos, prefijos o `trigram`.
3. Embeddings: 2 proveedores como mínimo, con el mismo conjunto.
4. Híbrida (RRF) con la mejor léxica y el mejor embedding.
5. Reranker, solo si 3 o 4 fallan en el orden de las primeras posiciones.

---

## 7. Comparativa y recomendación preliminar

| Criterio | Léxica (BM25 / FTS5) | Embeddings | Híbrida |
|---|---|---|---|
| Paráfrasis e informalidad | ❌ Mal sin listas manuales | ✅ Bien | ✅ Bien |
| Datos exactos (nombre de curso) | ✅ Bien | ⚠️ Puede confundir vecinas | ✅ Bien |
| Dependencias Python | Ninguna | Ninguna (HTTP con `urllib`) | Ninguna |
| Servicio externo / API key | No | Sí | Sí (con *fallback* a léxica) |
| Coste por mensaje | 0 | Muy bajo | Muy bajo |
| Latencia | ~ms | + llamada HTTP | + llamada HTTP |
| Estabilidad del umbral | ❌ Cambia al crecer la base | ✅ Más estable | ⚠️ Un parámetro más |
| Datos de clientes a terceros | No | Sí (RGPD) | Sí (RGPD) |
| Explicable en el dashboard | ✅ | ⚠️ | ⚠️ |
| Cambios en el esquema | No | `model_calls` (4.5) | `model_calls` (4.5) |
| Mantenimiento | Listas de sinónimos y variantes | Recalibrar al cambiar de modelo | Ambos |

**Recomendación preliminar** (a confirmar con la evaluación):

1. Definir el formato de las FAQ (sección 2) y la interfaz `search()` (5.1).
2. Implementar primero la **léxica con FTS5**: no tiene dependencias, sirve de referencia
   para comparar y queda como *fallback* si la API de embeddings falla.
3. Construir el conjunto de prueba y medir.
4. Esperamos que la léxica se quede corta con el español informal de Instagram. Si es así,
   añadir **embeddings por API** y combinarlos en una **híbrida**, que es probablemente el
   destino final.
5. Documentar la elección en `docs/decisions/0002-rag.md`.

---

## 8. Decisiones abiertas

1. **Formato de las FAQ:** ¿JSON con `variants`, como propone la sección 2? ¿Quién las
   escribe y revisa?
2. **Tamaño esperado de la base:** decenas o cientos de FAQ cambia poco aquí, pero miles sí
   (base vectorial, coste de indexado).
3. **Proveedor de embeddings**, si se usan: calidad en español, precio y contrato de
   encargado de tratamiento (RGPD).
4. **Dónde vive el conjunto de prueba:** con preguntas inventadas puede ir en el repo (p. ej.
   junto a los tests de `modules/rag/`); con mensajes reales anonimizados, no. Cambiar la
   estructura de carpetas hay que consultarlo antes.
5. **Registro de las llamadas de embeddings** en `model_calls` (sección 4.5).
6. **Reescritura de la consulta con contexto** (5.2): ¿la hace el árbitro del enrutador o
   el RAG?
