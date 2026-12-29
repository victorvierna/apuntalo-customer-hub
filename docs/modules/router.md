# Enrutador (`modules/router/`)

Decide quién contesta un mensaje: el asistente o Bárbara. **Solo decide y redacta:** no guarda nada en
la base de datos ni envía nada al cliente. Eso lo hará quien lo conecte con el gateway.

```
mensaje ─> reglas ─┬─> solo emojis ────────────────> no se contesta
                   ├─> pide hablar con una persona ─> Bárbara
                   ├─> "gracias", "vale"… ─────────> respuesta fija
                   └─> RAG (3 fragmentos) ─> Qwen 4 ─┬─> responde
                                                     └─> no lo sabe ─> Bárbara
```

## Archivos

| Archivo | Qué hace |
|---|---|
| `router.py` | `Router(search, model).route(RouteRequest)` devuelve un `RouteDecision`. |
| `rules.py` | Los mensajes evidentes, que no necesitan modelo. |
| `prompt.py` | El prompt y cómo se lee la respuesta: si el modelo no lo sabe y quitar la línea `CONFIANZA` y las negritas, que Instagram no muestra. |
| `__main__.py` | Para probarlo desde la terminal. |
| `modules/models/gohan.py` | Cliente del Qwen 4 32B MoE del servidor de Víctor. |
| `shared/types/routing.py` | `RouteRequest`, `RouteDecision`, `Action` y `HandoffReason`. |

## Probarlo

Necesita `VICTOR_LLM_URL` y `VICTOR_LLM_API_KEY` en `env/apis.env`. No usar con mensajes de clientes
reales: el texto sale a un servidor externo.

```
uv run python -m modules.router
```

## Decisiones

- **Un solo modelo, sin umbral.** En el benchmark, el Qwen 4 resolvió el 69 % con un 5 % de errores sin
  umbral, con la búsqueda BM25 (PR #28). El LLM de la cascada (`enrutador-alternativas.md`, 4.3) entraría
  donde ahora se pasa a Bárbara.
- **El prompt y los 3 fragmentos son los del benchmark**, sin cambios, para que sus resultados sirvan.
- **Historial:** el modelo recibe la conversación anterior y el RAG hace dos búsquedas, como se decidió
  en `enrutador-alternativas.md`, sección 3.
- **Si el modelo falla, el error sale del enrutador.** Quien lo llame decide si reintenta: el
  procesamiento sigue abierto en la base de datos.

## Limitaciones

- **No hay clasificador de intención.** Las peticiones ("¿puedes cancelar mi cita?") deberían ir siempre
  a Bárbara, pero dependen de que el modelo diga que no lo sabe: de las 7 del dataset, 5 van a Bárbara
  y 2 las contesta explicando los pasos. Pedir una persona sí tiene regla, pero solo reconoce las formas
  más habituales de decirlo.
- No está medido con la búsqueda híbrida ni con historial.
- `HelpIndex` solo se puede usar desde el hilo que lo creó (SQLite).

## Para conectarlo

1. Leer los procesamientos pendientes (`unfinished_accepted_runs()`) y montar el `RouteRequest`.
2. Guardar la decisión. `IGNORE` no tiene `action` en la base de datos: es `outcome = 'stored_only'`.
   La respuesta fija tampoco encaja: `answer` exige `tier` `slm` o `llm`.
3. Con `ANSWER`, enviar `reply`. Con `HANDOFF`, crear la derivación con `handoff_reason`.
