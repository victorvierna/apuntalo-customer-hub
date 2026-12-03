# Mejora: traducir los mensajes que no están en español

> **Estado:** mejora prevista para **después del MVP**. Primero hay que tener el producto funcionando
> en español de principio a fin (lector → gateway → enrutador → RAG → modelo → envío). Este
> documento recoge el problema y lo ya hablado para no perderlo; no hay que implementarlo todavía.
> **Fecha:** 2026-12-02
> **Relacionado:** `docs/benchmarks/enrutador/02-slm-finalistas/informe.md` (resultados en
> italiano), `docs/decisions/0002-rag-busqueda-hibrida.md`, `data/faqs/evaluacion-enrutador/`
> (subconjunto en italiano).

---

## 1. El problema

Algunos clientes de Apúntalo escriben en **italiano** (nos lo dijo Víctor). Todo lo demás está en
español: las guías de `data/faqs/ayuda/`, los prompts del enrutador y del SLM, y el criterio de
qué se responde y qué se deriva.

Lo que ya hemos medido (benchmark 2 del enrutador, v1, solo 30 mensajes en italiano escritos por
Claude, así que son pocos para sacar conclusiones firmes):

| Qué | Resultado |
|---|---|
| Búsqueda solo con BM25 (por palabras) | Con palabras en italiano casi no encuentra nada, y con eso fallan todos los SLM (Qwen llega al 33 % de errores) |
| SLM con la guía correcta | `qwen3.5:4b` resuelve el 73 % con un 10 % de errores |
| Idioma de la respuesta | Solo Qwen contesta en italiano; los demás finalistas contestan en español |

La búsqueda híbrida de la `0002` añade embeddings multilingües (`multilingual-e5-small`), que
deberían encontrar fragmentos aunque la pregunta esté en italiano. **No está medido**: su
evaluación (104 preguntas) es solo en español.

Si cada pieza tuviera que entender varios idiomas, habría que repetir los prompts, los ajustes y
los benchmarks por idioma. Esta mejora lo evita: **todo lo de dentro funciona solo en español**.

## 2. Lo que se propone: un traductor delante del enrutador

```
mensaje ─> gateway ─> ¿en qué idioma está?
                         ├─ español ──────────────────────────> enrutador ─> RAG ─> modelo ─┐
                         └─ otro ─> traducir al español ──────> enrutador ─> RAG ─> modelo ─┤
                                                                                            │
cliente <────────── traducir la respuesta a su idioma (si no era español) <─────────────────┘
```

- **El enrutador, el RAG y los prompts no cambian.** Reciben siempre español.
- **BM25 vuelve a servir**, porque busca palabras en español dentro de guías en español.
- **`messages` guarda el mensaje original**, como ahora: Bárbara lo lee tal cual. La traducción
  solo existe para el procesado (y para las grabaciones y los logs, si hace falta depurar).
- **Si se deriva a Bárbara**, ella ve el original. Se le puede mostrar la traducción al lado,
  como ayuda.

### 2.1 Detectar el idioma

Los mensajes de Instagram son muy cortos ("ok", "grazie", "👍", "hola!!"), y ahí cualquier
detector duda. La regla: **por defecto, español**. Solo se traduce cuando el detector está claro
de que el mensaje está en otro idioma. Si se equivoca, el peor caso es que un mensaje en italiano
entre sin traducir, que es lo que pasa hoy.

Opciones (locales y ligeras): `lingua-py`, `langid.py` o el modelo de identificación de idioma de
fastText. Hay que comprobar la licencia de cada una antes de elegir.

También se puede usar el idioma de mensajes anteriores de la misma conversación para los mensajes
cortos que no dicen nada por sí solos.

### 2.2 El traductor

Tiene que ser **local**, por el mismo motivo que los embeddings de la `0002`: no enviar mensajes
de clientes a un tercero (RGPD).

| Opción | A favor | En contra |
|---|---|---|
| **El mismo SLM** (`qwen3.5:4b` en Ollama) | Sin dependencias nuevas; ya entiende italiano | Más lento que un traductor dedicado; puede "contestar" en vez de traducir |
| **`Helsinki-NLP/opus-mt-it-es`** (y `es-it` para volver) | Pequeño y rápido en CPU | Un modelo por par de idiomas |
| **M2M100 (418 M)** | Licencia MIT, muchos idiomas en un solo modelo | Más pesado |
| ~~NLLB-200~~ | El más conocido | **Licencia no comercial (CC-BY-NC)**: no vale para Apúntalo |

La elección se hace con una evaluación (sección 4), no por adelantado. Antes de usar cualquiera,
se revisa la licencia en su ficha.

### 2.3 La respuesta, de vuelta al idioma del cliente

Dos formas, que se comparan en la evaluación:

- **Traducir la respuesta** con el mismo traductor (la del diagrama). Todo el sistema sigue en
  español.
- **Pedir al modelo que responda en el idioma del cliente**, dándole el mensaje original y las
  guías en español. Ahorra una traducción, pero de los SLM probados solo Qwen lo hace.

**Cuidado con los nombres de la interfaz.** Las guías citan botones y menús en español
("**Escríbenos por WhatsApp**", "**Mi perfil**"). La aplicación permite cambiar de idioma, así que
un cliente italiano puede tener la interfaz en italiano. Una traducción libre puede inventarse un
nombre de botón que no existe. Hay que comprobar cómo se llaman en italiano en la aplicación o
dejarlos en español entre comillas.

## 3. Alternativas que se descartan como solución principal

Se midieron o plantearon para el italiano (decisión de Dani, 2026-12-01). Se mantienen como punto
de comparación en la evaluación:

- **A, directo:** el SLM recibe el italiano y responde en italiano. Depende de que el SLM sepa
  italiano (solo Qwen) y de que la búsqueda encuentre la guía.
- **C, todo lo que no es español va al LLM.** Sencillo y probablemente bueno, pero paga el LLM
  en todos esos mensajes. Puede tener sentido si llegan muy pocos.

## 4. Cómo evaluarlo (cuando toque)

1. **Casos:** el dataset ya tiene 30 mensajes en italiano (25 traducciones de preguntas de las
   guías y 5 trampas), pero los escribió Claude. Siguiendo a Víctor, conviene añadir **pocos casos
   claros escritos a mano**, y los reales en italiano si llegan en las exportaciones de Bárbara.
2. **Comparar A, B (esta mejora) y C** con los mismos casos y el mismo tribunal de jueces que el
   benchmark 2: qué % se resuelve, cuántos errores, cuánto tarda y cuánto cuesta.
3. **Revisar los errores uno a uno** y clasificarlos por causa (detector, traducción de ida,
   búsqueda, modelo, traducción de vuelta) y por gravedad, antes de fijarse en el porcentaje.
4. Medir también la búsqueda híbrida en italiano **sin traducir**: si ya encuentra bien las guías,
   la traducción de ida aporta menos.

Un dato que hay que pedir a Apúntalo: **cuántos mensajes llegan en italiano** (y en otros
idiomas). Si son muy pocos, la opción C puede bastar.

## 5. Riesgos

- **Una mala traducción cambia el significado** y el enrutador decide sobre algo que el cliente no
  ha dicho. Se ve en la evaluación (paso 3).
- **Latencia:** una o dos llamadas más, solo en los mensajes que no están en español.
- **Mensajes mezclados** (español e italiano en el mismo mensaje): el detector puede dudar. Por la
  regla de 2.1, entran como español.

## 6. Orden propuesto (después del MVP)

| Paso | Qué | Depende de |
|---|---|---|
| 1 | Preguntar cuántos mensajes llegan en italiano | Nada |
| 2 | Añadir casos en italiano escritos a mano (y reales, si los hay) | Exportaciones de Bárbara |
| 3 | Medir la búsqueda híbrida en italiano sin traducir | Paso 2 |
| 4 | Detector de idioma + traductor, y comparar A, B y C | Pasos 2 y 3, MVP funcionando |
| 5 | Integrarlo entre el gateway y el enrutador | Paso 4 y acuerdo del equipo |
