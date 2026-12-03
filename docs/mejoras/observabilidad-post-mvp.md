# Mejora: piezas de observabilidad para después del MVP

> **Estado:** mejora prevista para **después del MVP**. Durante el MVP no se añade ningún
> contenedor de observabilidad (decisión 7.2 de `docs/architecture/observabilidad-alternativas.md`):
> logger de la librería estándar, salud en SQLite y `docker logs | jq`. Este documento recoge
> las piezas que se pueden añadir después, qué aporta cada una y cuándo merece la pena.
> **Fecha:** 2026-11-30
> **Relacionado:** `docs/architecture/observabilidad-alternativas.md` (secciones 3, 4, 5.7, 7 y 8),
> `docs/mejoras/filtrado-pii.md`.

---

## 1. Punto de partida (lo que tendrá el MVP)

| Señal | En el MVP | Dónde está decidido |
|---|---|---|
| Logs técnicos | JSON por stderr, contexto con `contextvars`, lista blanca de campos; archivos por proceso si se define `LOG_DIR` | 2.8 |
| Salud | Latidos, muestras periódicas y un vigilante con alertas, todo en SQLite (M2) | 3.4 |
| Reproducibilidad | Versiones selladas en cada run (P1) y grabación de prompts y respuestas durante 30 días (P2) | 4.3, 4.8 |
| Paneles | Vistas SQL; semáforo en el dashboard de `platform/` cuando exista | 7.2 |

Todo lo de abajo se apoya en esto sin reescribirlo.

## 2. Requisitos que el MVP tiene que respetar

Si el MVP no cumple esto, las piezas de este documento dejan de ser baratas:

1. **Usar siempre la fachada** de `modules/observability/` (`log`, `metric`, `span`); nadie
   llama a `logging` ni a otra librería directamente.
2. **Las comprobaciones de salud como vistas SQL**, no como lógica suelta en Python: así las
   reutilizan el vigilante, `/metrics` y Grafana.
3. **Nombres de métricas y atributos según las convenciones semánticas de OpenTelemetry**,
   incluidas las de GenAI (`gen_ai.client.operation.duration`, `gen_ai.request.model`…).
4. **Al menos un proceso permanente** que pueda servir `/metrics` (depende de cómo se
   arranquen el lector y el gateway, `gateway.md` decisión abierta 1). Si todo se lanza con
   cron, hará falta un proceso pequeño que solo sirva `/metrics` leyendo SQLite.
5. **`docker logs` limitado** (`max-size`, `max-file`): sin Loki, son la única copia.

## 3. Piezas

Cada pieza indica qué aporta, qué necesita y **cuándo** merece la pena. El "cuándo" es lo
importante: no se añade nada solo porque se pueda.

### 3.1 Alloy + Loki: logs centralizados

- **Qué aporta:** buscar en los logs de todos los procesos desde un sitio, filtrar por campo
  (`{service="apuntalo-core"} | json | run_id = "42"`) y enlazarlos desde Grafana.
- **Qué necesita:** dos contenedores y dos archivos de configuración en `docker/`. **No cambia
  el código**: Alloy lee el stderr de los contenedores (`loki.source.docker`), los archivos de
  `LOG_DIR` (`loki.source.file`) o journald (`loki.source.journal`).
- **Cuidados:**
  - Etiquetas pocas y fijas (`service`, `component`, `level`); los ids van dentro del JSON,
    nunca como etiqueta.
  - Retención de 14 días, igual que los archivos.
  - Alloy no debe leer `storage/logs/raw/` (logs sin filtrar de `filtrado-pii.md`).
  - Se usa Alloy y no Promtail: Promtail está obsoleto, y Alloy es además el colector de
    OpenTelemetry (3.5).
- **Cuándo:** cuando `docker logs | jq` se quede corto, por ejemplo al buscar un error entre
  varios procesos o varios días.

### 3.2 Endpoint `/metrics` + Prometheus: series temporales

- **Qué aporta:** historial de métricas de salud con resolución fina (cola, latencias,
  errores, lector vivo) y consultas de tendencias que en SQLite serían incómodas.
- **Qué necesita:** un módulo nuevo en `modules/observability/` con `http.server` (librería
  estándar) que devuelva el formato de texto de Prometheus, y un contenedor de Prometheus que
  lo lea cada 15–30 s. Dos tipos de métricas:
  - **En memoria:** contadores e histogramas (ráfagas por resultado, latencia de cada llamada a
    un modelo, fallos de instagram-cli). Lo laborioso son los histogramas (buckets
    acumulados, `_sum` y `_count`).
  - **Calculadas con SQL en cada lectura:** reutilizan las vistas de salud del MVP (edad del
    pendiente más antiguo, runs atascados, filas `failed`, coste del día).
- **Cuándo:** cuando se quiera ver la evolución de la salud más allá de las muestras de
  SQLite, o al montar Grafana.

### 3.3 Grafana: paneles

- **Qué aporta:** tres paneles:
  1. **Salud:** tasa, errores y duración (RED) + saturación de la cola; semáforo por componente.
  2. **Negocio:** coste, % resuelto, derivaciones, acuerdo del enrutador.
  3. **Depuración de un run:** con la variable `run_id`, sus filas de SQLite y sus logs de Loki
     en la misma pantalla.
- **Qué necesita:** un contenedor; fuentes de datos SQLite (plugin `frser-sqlite-datasource`),
  Prometheus y Loki; **todo como código** (*provisioning* versionado en git), nunca configurado
  a mano.
- **Cuidados:**
  - El plugin de SQLite necesita escribir el archivo `-shm` de WAL aunque solo lea: el volumen
    no puede ser de solo lectura. Hay que probarlo.
  - Grafana puede leer conversaciones. Se acepta mientras lo administre una sola persona; si
    cambia, los paneles deben consultar solo vistas agregadas.
  - Nunca expuesto a internet sin autenticación.
- **Cuándo:** cuando el semáforo de `platform/` y las consultas SQL no basten, o para las
  figuras del TFG. Es la pieza que antes aporta valor visible: se puede añadir sola, leyendo
  solo SQLite, antes que Loki y Prometheus.

### 3.4 Alertas en Grafana y SLO

- **Qué aporta:** alertas por síntomas (sesión de Instagram caducada, lector parado, runs
  atascados, coste por encima del presupuesto) y alertas por **ritmo de consumo del
  presupuesto de error** (*multi-window burn rate*, del libro de SRE de Google) sobre los SLO.
- **Qué necesita:** Grafana (3.3) y SLO concretos (decisión abierta 4 del estudio). Reglas
  como archivos en git. Grafana Alerting evita el contenedor de Alertmanager.
- **Cuidado:** **una sola fuente de alertas.** Al activarlas, se retira el vigilante del MVP o
  se deja solo para lo que Grafana no cubra; si avisan los dos, llegan avisos duplicados.
- **Cuándo:** cuando haya datos reales para fijar los SLO.

### 3.5 OpenTelemetry + Tempo: trazas (experimento del TFG)

- **Qué aporta:** un modelo único para logs, métricas y trazas; ver por dónde pasó un mensaje
  (lector → cola → gateway → enrutador → modelo → envío) y cuánto tardó cada paso; correlación
  automática entre logs y trazas, y *exemplars* (de un pico de latencia a la traza que lo
  causó).
- **Qué necesita:**
  - `opentelemetry-api`, `opentelemetry-sdk` y el exportador OTLP (con `uv`, si se adopta en la
    PR #21; toda dependencia se consulta antes).
  - Cambiar la **implementación** de la fachada, no las llamadas.
  - Activar el receptor OTLP en Alloy y añadir Tempo.
  - La columna `trace_id` en `processing_runs` (esquema v6) para saltar de la BD a la traza.
- **Cómo se evalúa:** ejecutando las dos vías en paralelo (`/metrics` + stderr frente a OTLP)
  y comparando esfuerzo, sobrecoste, tiempo de detección y capacidad de diagnóstico. Es la
  comparación "observabilidad a medida frente a pila estándar" del TFG.
- **Cuándo:** al final, cuando 3.1–3.3 estén en marcha.

### 3.6 Grabar solo casos límite

- **Qué aporta:** seguir aprendiendo de los casos difíciles (derivaciones, puntuación cerca del
  umbral, respuestas bloqueadas, errores, correcciones de Bárbara) sin guardar todas las
  conversaciones.
- **Qué necesita:** el filtro de PII con modelo NER (`docs/mejoras/filtrado-pii.md`).
- **Cuándo:** cuando haya un flujo real de datos y el equipo dé por estable el sistema (4.8).
  Hasta entonces se graban todas las llamadas.

### 3.7 Arnés de repetición y casos de regresión

- **Qué aporta:**
  - **Repetir un run con las respuestas grabadas** y comprobar que sale lo mismo (R-b, 4.1).
  - **Repetirlo con el modelo real** y medir cuánto coincide (R-c).
  - Probar en lote cómo cambiarían los resultados con otro umbral.
  - Convertir casos reales, seudonimizados, en **tests de regresión**: cada cambio de prompt,
    umbral o FAQ se evalúa contra ellos antes de mergear.
- **Qué necesita:** las grabaciones (4.8) y la función de reconstrucción con su `prompt_hash`;
  el reloj y el cliente del modelo inyectables en todos los módulos (6.3). Los casos de
  regresión **nunca van a git** con datos de clientes: se revisan y anonimizan a mano o se
  quedan en `storage/`.
- **Cuándo:** en cuanto haya grabaciones suficientes y cambios de prompt o umbral que validar.

### 3.8 Batería de inyección de fallos

- **Qué aporta:** demostrar que el sistema es resiliente: para cada fallo del catálogo (5.1),
  medir el tiempo hasta que salta la alerta (MTTD) y si los paneles permiten ver la causa.
- **Qué necesita:** las alertas (vigilante o 3.4) y un modo de pruebas que simule cada fallo
  (instagram-cli caído, sesión caducada, modelo lento, BD bloqueada…).
- **Cuándo:** cuando la resiliencia (pilar 4) esté implementada. Da resultados cuantitativos
  para el TFG.

### 3.9 Herramientas de observabilidad de LLM (descartadas, para revisar)

Langfuse, Phoenix y similares se descartaron (4.6): solapan con `model_calls` y las
grabaciones, y autoalojarlas pide varios servicios (Langfuse usa PostgreSQL y ClickHouse).
**Solo se revisarían** si revisar las grabaciones con SQL resulta demasiado incómodo, y siempre
autoalojadas: nunca en la nube, porque los mensajes de clientes saldrían a un tercero.

## 4. Orden sugerido

| Paso | Pieza | Contenedores nuevos | Depende de |
|---|---|---|---|
| 1 | Grafana leyendo SQLite (3.3, solo panel de negocio y salud) | 1 | Vistas SQL del MVP |
| 2 | Alloy + Loki (3.1) | 2 | `docker logs` con formato JSON (ya en el MVP) |
| 3 | `/metrics` + Prometheus (3.2) | 1 | Proceso permanente |
| 4 | Alertas y SLO en Grafana (3.4) | 0 | 1–3 y SLO decididos |
| 5 | Arnés de repetición y casos de regresión (3.7) | 0 | Grabaciones (4.8) |
| 6 | Grabar solo casos límite (3.6) | 0 | Filtro de PII con NER |
| 7 | Inyección de fallos (3.8) | 0 | Pilar 4 implementado |
| 8 | OpenTelemetry + Tempo (3.5) | 1 | 1–3 en marcha |

Los pasos 5–7 no dependen de la pila y se pueden adelantar si aportan más en ese momento.
