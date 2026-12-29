# Qwen 4 32B MoE frente a Qwen 3.8 27B y qwen3.5:4b

> **Borrador (2026-12-30):** redactado a partir de `resumen.md` y de los juicios. Pendiente de que
> Dani lo revise y escriba la decisión.

## Objetivo

Víctor pidió en la PR #27 evaluar el Qwen 4 32B MoE, que ya corre en su servidor, para ver si reduce
de forma notable los mensajes que se derivan al LLM.

## Cómo se hizo

Los mismos 285 casos, fragmentos, prompt (v2) y jueces que en `../03-qwen-27b/`. Los números del 27B
y del 4B salen de esa carpeta. Coste: 0,21 $ de jueces; el modelo no tiene coste por llamada.

| Paso | Orden |
|---|---|
| 1 | `python -m modules.router.benchmark.slm_generar --models qwen4-32b-moe@gohan --prompt v2 --out docs/benchmarks/enrutador/04-qwen4-32b` |
| 2 | `python -m modules.router.benchmark.slm_juzgar --tribunal api --dir docs/benchmarks/enrutador/04-qwen4-32b` |
| 3 | `python -m modules.router.benchmark.slm_analizar --dir docs/benchmarks/enrutador/04-qwen4-32b --titulo "…"` |

## Resultados en español (130 mensajes)

| | RAG actual (BM25): resuelve / errores / al LLM | Guía correcta: resuelve / errores / al LLM |
|---|---|---|
| **Qwen 4 32B MoE**, sin umbral | **69 % / 5 % / 25 %** | **77 % / 4 % / 19 %** |
| Qwen 3.8 27B, sin umbral | 62 % / 4 % / 34 % | 73 % / 2 % / 25 % |
| qwen3.5:4b, con umbral de ≤ 5 % de errores | 45 % / 5 % / 50 % | 58 % / 5 % / 37 % |

**Qué hay dentro de lo que va al LLM, con el RAG actual:**

| | Qwen 4 | 27B | 4B con umbral |
|---|---:|---:|---:|
| Bien derivado: no está en las guías | 24 | 25 | 21 |
| Bien derivado: el umbral frena una respuesta mala | – | – | 18 |
| Derivado de más: el umbral frena una respuesta buena | – | – | 17 |
| Sin medir: se calla en una pregunta de las guías | 9 | 19 | 9 |
| **Total** | **33** | **44** | **65** |

Lo que se ve:

1. **Deriva la mitad que el 4B con umbral** (33 mensajes frente a 65) con casi los mismos errores (7
   frente a 6), y 11 menos que el 27B.
2. **Queda poco margen para derivar menos:** 25 de los 130 mensajes no están en las guías y deben
   derivarse siempre. El Qwen 4 deriva 33.
3. **Frente al 27B responde más y se equivoca algo más** (7 errores frente a 5 con el RAG actual; 5
   frente a 3 con la guía correcta). Son 2 mensajes: no es una diferencia concluyente.
4. **Italiano** (25 mensajes): 96 % resuelto con la guía correcta; con el RAG actual, 36 % resuelto y
   16 % de errores.

## Errores en español con el RAG actual (7 de 130)

| Caso | Pregunta | Qué hizo | 27B |
|---|---|---|---|
| ENR-0005 | "No veo Usuarios con acceso. ¿Dónde está?" | Dice que un administrador también puede verlo | Bien |
| ENR-0017 | "¿Cómo marco una ausencia real?" | Explica bloquear días en vez de "Marcar No asistió" | Mal |
| ENR-0022 | "¿Importar contactos una vez mantiene todos sus cambios sincronizados?" | Dice bien que no, pero da una ruta equivocada | Bien |
| ENR-0048 | "¿Dónde descargo la factura de Apúntalo?" | Da una ruta que no es la de la referencia | Mal |
| ENR-0091 | "Bajo el precio de una cita que ya cobré. ¿Se devuelve la diferencia?" | Dice bien que no, pero explica la cancelación | Se calla |
| ENR-0094 | "Borré la agenda y he creado otra. ¿Dónde están las citas anteriores?" | Dice que las citas siguen en la aplicación | Bien |
| ENR-0131 | Trampa: "¿Hay periodo de prueba gratis?" | Responde que sí | Se calla |

En los 7, al preguntarle si su respuesta está en los fragmentos, contesta que sí: sin probabilidades,
la verificación no filtra ninguno.

ENR-0131 es discutible: la guía de suscripción sí menciona "las citas restantes de la prueba", pero no
explica las condiciones (en el dataset está marcada como `parcial`).

## Limitaciones

- **Sin umbral de confianza:** la API del servidor solo devuelve texto, sin logprobs. El desglose de
  `resumen.md` usa la única señal disponible, la confianza que dice el modelo, que no sirve con el RAG
  actual (AUROC 0,44). Por eso aquí se compara sin umbral.
- **No es repetible al 100 %:** la API no deja fijar la temperatura ni la semilla y se ha hecho una
  sola pasada. Diferencias de 1-2 puntos no significan nada.
- La primera pasada dio 46 errores 502, por un límite de tokens demasiado bajo en la verificación. Se
  corrigió y los 285 casos tienen respuesta; los intentos fallidos siguen en `respuestas.jsonl`.
- El RAG medido es solo BM25: falta repetirlo con la búsqueda híbrida y con los mensajes reales.

## Decisión

Pendiente.
