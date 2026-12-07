# Mejora: vistas de salud y de negocio que faltan

> **Estado:** pendiente. Se añaden cuando existan los datos que leen, aunque sea durante el MVP.
> **Fecha:** 2026-12-03
> **Relacionado:** `docs/architecture/database.md` (sección 10),
> `docs/architecture/observabilidad-alternativas.md` (3.2 y 7.2), `shared/db/init_db.py` (`VIEWS`).

---

## 1. Punto de partida

La primera tanda de vistas está en `shared/db/init_db.py` (`VIEWS`) y se recrea cada vez que se
ejecuta el script:

| Vista | Indicador | Qué devuelve |
|---|---|---|
| `v_queue_health` | S3 | Por cuenta: mensajes pendientes, desde cuándo espera el más antiguo y filas `failed` |
| `v_open_runs` | S4 | Runs aceptados que nadie ha contestado ni derivado |
| `v_runs_daily` | S2 y "% resuelto" | Runs terminados por día y resultado |
| `v_ungrounded_replies` | S9 | Respuestas del asistente sin FAQ que las respalden (siempre vacía) |
| `v_model_calls_daily` | S7, S8, coste y *fallback* | Llamadas por día y modelo: errores, *timeouts*, *fallbacks*, latencia media y coste |
| `v_handoffs_daily` | S10 y "derivaciones por motivo" | Derivaciones por día y motivo |

Se eligieron estas porque no dependen del enrutador. Todas devuelven hechos (cuentas y fechas),
nunca umbrales ni la hora actual: los umbrales llegarán con los SLO (decisión abierta 4).

## 2. Lo que falta y qué necesita

### 2.1 Métricas de negocio (`database.md`, sección 10)

| Métrica | Qué necesita para tener datos |
|---|---|
| Tiempo en cola (`inbound_queue.started_at − enqueued_at`) | Nada: ya hay datos. No entró en la primera tanda |
| Mensajes de personas bloqueadas que no se contestaron (`gateway_result = 'blocked_contact'`) | Nada: el gateway ya los registra |
| Personas que escriben por más de un canal o cuenta | Nada, aunque con una sola cuenta casi siempre saldrá 0 |
| Tiempo de respuesta del bot (`processing_runs.finished_at − started_at`) | El enrutador y el envío: hoy los runs aceptados no se cierran |
| Tráfico y coste por tipo de modelo (`tier`) | Redefinir `processing_runs.tier` con la cascada SLM → LLM (`enrutador-alternativas.md`, sección 7). Mientras, `v_model_calls_daily` da el coste por modelo |
| % de decisiones escaladas al árbitro (`decided_by = 'arbiter'`) | Igual: con la cascada ya no hay árbitro. Hay que decidir qué la sustituye (p. ej. % de respuestas que pasan del SLM al LLM) |
| Acuerdo entre clasificador y árbitro | Igual que la anterior |
| Sobrecoste de latencia del enrutador (`routing_decisions.latency_ms` por fase) | El enrutador escribiendo en `routing_decisions` |
| Respuestas bloqueadas por el gateway de salida (`output_result`) | El gateway de salida |
| Intentos de *prompt injection* bloqueados (`blocked_injection`) | La comprobación de *prompt injection* (`gateway.md`, "Fuera de este documento") |
| Propuestas de bloqueo del enrutador y cuántas confirma Bárbara | El enrutador proponiendo bloqueos y el dashboard para confirmarlos |
| Tiempo de respuesta de Bárbara (`handoffs.answered_at − created_at`) | El dashboard de `platform/` rellenando `answered_at` |
| Conocimiento pendiente de añadir a las FAQ (`kb_decision = 'add'`) | El dashboard de `platform/` |

### 2.2 Indicadores de salud (`observabilidad-alternativas.md`, 3.2)

| Indicador | Qué necesita |
|---|---|
| S1 Frescura (del mensaje del cliente a la respuesta o la derivación) | El envío, que registre cuándo sale la respuesta |
| S5 Lector vivo y S6 Sesión de Instagram válida | Los latidos (`component_heartbeats`, del próximo cambio de esquema, 7.1) |
| S7, percentil 95 de la latencia | Datos reales en `model_calls`. En SQLite es una consulta con funciones de ventana; mientras, `v_model_calls_daily` da la media |
| S10, comparación con la media de 7 días | Nada en SQL: `v_handoffs_daily` ya da los datos y la comparación es del vigilante, con su umbral |
| S11 Base de datos (tamaño, disco, `PRAGMA quick_check`) | No sale de una vista: lo mide el vigilante |

## 3. Ajustes de las vistas que ya existen

- **`v_ungrounded_replies` y las respuestas `social`.** El enrutador contestará los mensajes
  sociales con el SLM, sin RAG y sin dar datos (`enrutador-alternativas.md`, sección 3). Cuando
  se añada `social` al esquema, la vista tiene que excluir esas respuestas o las marcará como
  "inventadas".
- **Índice en `faq_retrievals(run_id)`.** `v_ungrounded_replies` busca las FAQ de cada run y esa
  columna no tiene índice. Con el volumen del MVP no se nota; conviene añadirlo en el próximo
  cambio de esquema.
