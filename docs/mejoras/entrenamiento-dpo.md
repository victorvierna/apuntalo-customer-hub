# Mejora: entrenar el SLM con DPO

> **Estado:** mejora prevista para **después del MVP** (sugerencia de Víctor: opcional, pero muy
> buena para el TFG). El MVP usa `qwen3.5:4b` tal cual, con prompt y RAG, sin entrenar nada. Este
> documento recoge el problema y lo ya hablado para no perderlo; no hay que implementarlo todavía.
> **Fecha:** 2026-12-02
> **Relacionado:** `docs/benchmarks/enrutador/02-slm-finalistas/informe.md` (análisis de errores
> caso a caso y prompt v2).

---

## 1. El problema

En el benchmark 2 se miraron uno a uno los errores de Qwen. Hay un tipo que **el umbral de confianza
no filtra**: las preguntas ambiguas. Ante "Quiero cancelar", Qwen explica cómo cancelar una cita sin
preguntar si se refiere a una cita, a la suscripción o a un pago. Está muy seguro (P(sí) de 0,72 a
0,98) porque lo que dice sí está en las guías; el fallo es **no preguntar**.

El prompt v2 lo mejora mucho, pero no del todo:

| Español, guía correcta | Prompt v1 | Prompt v2 |
|---|---:|---:|
| Aclara cuando debe (9 preguntas ambiguas) | 0/9 | 6/9 |
| Pregunta sin necesidad (88 preguntas claras) | 0/88 | 2/88 |

Siguen además los errores de "sección equivocada" (responde con una parte de la guía que no es la
que toca, aunque la buena esté en los fragmentos).

Son datos de la v1 del benchmark (preguntas bien escritas). Hay que confirmarlos con los mensajes
reales de Bárbara antes de decidir nada.

## 2. Qué es DPO

**DPO (*Direct Preference Optimization*)** es una forma de ajustar un modelo con **pares de
respuestas** a un mismo mensaje: una buena (la preferida) y una mala (la rechazada). El modelo aprende
a preferir respuestas como la buena. No necesita un modelo de recompensa aparte (a diferencia de RLHF),
por eso es más sencillo.

Ejemplo de par:

| Mensaje | Preferida | Rechazada |
|---|---|---|
| "quiero cancelar" | "¿Quieres cancelar una cita, la suscripción o un pago?" | Explica cómo cancelar una cita |

DPO enseña **comportamiento** (preguntar cuando hay duda, ceñirse a la sección correcta, no
inventar), no contenido. Lo que dicen las guías lo sigue poniendo el RAG, así que si las guías cambian
no hay que volver a entrenar.

## 3. Lo que se propone

- **Qué se entrena:** el mismo `qwen3.5:4b`, con LoRA (solo se ajusta una parte pequeña de los
  pesos), usando la librería TRL de Hugging Face. Se haría en el servidor de Víctor.
- **De dónde salen los pares:** de los **errores reales**, no inventados (consejo de Víctor sobre
  casos generados por IA). La respuesta rechazada es la que dio el modelo; la preferida, la que debió
  dar, escrita o revisada por una persona. Las correcciones de Bárbara cuando el asistente se
  equivoca son la fuente natural.
- **Tipos de error que se buscan:** primero los que el prompt no arregla (ambiguas que siguen sin
  aclararse, sección equivocada). Los que ya arregla el prompt no necesitan DPO.
- **Licencia:** Qwen 3.5 es Apache 2.0, que permite ajustarlo y usarlo en Apúntalo (comprobarlo en
  la ficha del modelo antes de empezar).

## 4. Cómo evaluarlo

1. Los pares de entrenamiento **nunca** salen de los mensajes del benchmark: si no, el modelo
   aprendería el examen.
2. Mismo benchmark, mismos jueces, Qwen con prompt v2 **con y sin** DPO.
3. Comprobar sobre todo que no empeora: que no pregunte de más en mensajes claros, que no invente más
   en las trampas y que la señal de confianza (verificación sí/no) siga separando bien.
4. Mirar los errores que queden caso a caso, como en el benchmark 2.

## 5. Riesgos

- **Pocos datos:** si hay pocos errores reales, hay pocos pares. Mejor esperar a tenerlos que
  inventarlos.
- **Mantenimiento:** un modelo ajustado es un artefacto más que guardar y versionar, y hay que
  repetir el ajuste si se cambia de modelo base.
- **Efectos secundarios:** igual que el prompt v2 hizo que preguntara de más en 2 casos claros, el
  ajuste puede cambiar comportamientos que no se buscaban. Lo detecta el paso 3 de la evaluación.

## 6. Orden propuesto (después del MVP)

| Paso | Qué | Depende de |
|---|---|---|
| 1 | Benchmark con los mensajes reales de Bárbara y análisis de errores con el prompt actual | Exportaciones de Bárbara |
| 2 | Decidir si quedan errores que el prompt no arregla y merece la pena entrenar | Paso 1 |
| 3 | Reunir pares (errores reales + respuesta correcta revisada por una persona) | MVP en marcha, correcciones de Bárbara |
| 4 | Ajuste con LoRA + DPO y evaluación con y sin DPO | Paso 3, servidor de Víctor |
