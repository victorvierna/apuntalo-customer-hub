# Mensajes para evaluar el enrutador

Dataset para el benchmark del enrutador (`docs/architecture/enrutador-alternativas.md`): el
clasificador de intención, la confianza del SLM, el umbral, el RAG con y sin datos, la elección de
modelos y el ahorro final. **Nunca se indexa en el RAG.**

## Intenciones

| Intención | Qué es | Qué hace el sistema |
|---|---|---|
| `faq` | Pregunta sobre cómo funciona Apúntalo que se responde con las guías. Incluye quejas con un problema que la guía sabe arreglar | RAG + SLM, y LLM si el SLM duda |
| `social` | Sin pregunta ni petición: saludos, gracias, despedidas, reacciones. También "hola, tengo una duda" sin decir cuál | SLM con prompt social, sin RAG ni datos |
| `request` | Pide que hagamos algo o datos de su cuenta (cobrar, cancelar, saldo, factura) | Plantilla "un segundo, que lo consulto" → Bárbara |
| `out_of_faq` | No se responde con las guías: otros temas, comerciales, quejas sin solución en la guía | Bárbara |

## Formato de `mensajes.jsonl`

Un mensaje por línea:

| Campo | Qué es |
|---|---|
| `id` | `ENR-0001`… Estable: no se reutiliza aunque se borre el mensaje |
| `texto` | El mensaje del usuario |
| `historial` | Turnos anteriores `[{"rol": "usuario" \| "asistente", "texto": "…"}]`, vacío si no hay |
| `intencion` | `faq`, `social`, `request` u `out_of_faq` |
| `en_guias` | Si la respuesta está en las guías: `si`, `parcial`, `no`, o `null` si no aplica (`social`, `request`) |
| `idioma` | `es` o `it` (Apúntalo tiene algún cliente italiano; las guías solo están en español) |
| `tipo` | Solo en `out_of_faq` sintéticos: `trampa` = parece una pregunta sobre Apúntalo pero las guías no la responden |
| `origen` | `evaluacion-ayuda`, `sintetico` o `real` |
| `origen_id` | Pregunta de `evaluacion-ayuda/` de la que sale. La respuesta correcta, las referencias y los criterios se leen de allí, sin copiarlos |
| `generador` | Quién escribió el mensaje: `humano`, `claude`, `gemini`, `chatgpt`. Sirve para medir si un modelo saca mejor nota con mensajes de su propia familia |
| `split` | `ajuste` o `prueba`. Se asigna al final; `prueba` no se mira hasta la evaluación final |
| `revisado` | `true` cuando una persona ha comprobado la etiqueta |
| `notas` | Comentarios de la revisión |

## Cómo se ha construido

1. Las 104 preguntas de `evaluacion-ayuda/` se copian como `faq`, salvo las 7 de
   `abstenerse_dato_cuenta`, que piden datos o acciones de la cuenta y pasan a `request`.
2. Los mensajes sintéticos se generan con dos IA distintas siguiendo `prompts-generacion.md`.
3. Se revisan todos a mano (`revisado: true`).
4. Trampas (2026-11-30): 40 en español y 5 en italiano, escritas por Claude. Cada tema se buscó
   con `grep` en `data/faqs/ayuda/`: las que no aparecen son `en_guias: no`; tres que las guías
   responden a medias son `parcial` (explicado en `notas`).
5. Italiano (2026-11-30): 25 preguntas de `evaluacion-ayuda/` traducidas por Claude, con el mismo
   `origen_id`, así que la respuesta correcta es la misma (pero debe darse en italiano).
6. Cuando llegue el export anonimizado de conversaciones de Bárbara, se añaden como `origen: real`.
