# Prompts para generar mensajes sintéticos

Se usan **dos IA distintas** para que el dataset no tenga el estilo de una sola:

- **IA 1: Gemini** (gemini.google.com): tareas con las preguntas **impares**.
- **IA 2: ChatGPT** (chatgpt.com): tareas con las preguntas **pares**.

El juez que corrija las respuestas del benchmark no puede ser ninguna de estas dos.

## Cómo usarlos

1. Abre un chat nuevo en la IA y pega el **contexto** (sección de abajo) seguido de la **Tarea 1**.
2. Cuando responda, pide la siguiente tarea en el mismo chat: "Ahora la Tarea 2: …" (pega su texto).
3. Guarda cada respuesta tal cual en `generado/<ia>-tarea<N>.jsonl`, por ejemplo
   `generado/gemini-tarea1.jsonl`. Si la IA corta la respuesta, dile "sigue" y pega el resto en el
   mismo fichero.
4. Después, un script los junta en `mensajes.jsonl` con su id, su generador y `revisado: false`.

---

## Contexto (pegar al principio, en las dos IA)

Vas a ayudarme a crear mensajes de prueba para evaluar un asistente que contesta mensajes directos de Instagram.

## Contexto
Apúntalo es una aplicación web y móvil de reservas y citas para negocios con profesionales (peluquerías, fisioterapia, estética, academias, etc.). Tiene una cuenta de Instagram donde escriben:
- dueños de negocios y profesionales que usan Apúntalo,
- empleados con acceso a una agenda,
- clientes finales de esos negocios, que reservan citas con Apúntalo,
- gente que todavía no lo usa.

El asistente solo puede responder con lo que dicen las guías de ayuda. Estas guías cubren: primeros pasos, idioma y apariencia, datos y página de reservas del negocio, agendas/profesionales/accesos, horarios y disponibilidad, servicios, clientes y contactos, citas, reservas online, recordatorios y notificaciones, Google Calendar y Google Contacts, lista de espera, bonos de sesiones, cobros a clientes (señales, garantías, devoluciones, Stripe), suscripción/pagos/facturas/cupones, informe mensual, el asistente de la app, y la guía para clientes (reservar, cambiar o cancelar su cita).

El asistente NO tiene acceso a ninguna cuenta: no puede ver datos, ni cobrar, ni cancelar, ni cambiar nada.

## Las cuatro intenciones
- `faq`: pregunta sobre cómo funciona Apúntalo que se puede responder con las guías. También las quejas que llevan un problema que la guía sabe arreglar ("no me llegan los recordatorios, qué desastre").
- `social`: mensaje sin pregunta ni petición: saludos, agradecimientos, despedidas, reacciones, y también "hola, tengo una duda" sin decir cuál.
- `request`: pide que HAGAMOS algo por él o datos de su cuenta concreta ("cancelad mi suscripción", "¿cuánto me cobráis el mes que viene?", "cobra 50 € a este cliente").
- `out_of_faq`: no se puede responder con las guías: otros temas, propuestas comerciales, preguntas sobre cosas que la app no explica, o quejas sin nada que la guía pueda resolver.

## Estilo de los mensajes (muy importante)
Tienen que parecer mensajes REALES de Instagram escritos por gente de España, y muy variados entre sí:
- mezcla de bien escritos y mal escritos: sin tildes, faltas, abreviaturas (q, xq, tb, pq), todo en minúsculas, sin interrogaciones, "??", "!!!";
- longitudes distintas: desde 1-2 palabras hasta un párrafo contando su situación;
- algunos con emojis, algunos tipo "audio transcrito", algunos con dos frases seguidas;
- tonos distintos: educado, con prisa, enfadado, confuso, simpático;
- NADA de nombres reales, teléfonos, emails ni marcas inventadas. Si hace falta un nombre, usa uno genérico (Laura, Marcos).
- No repitas la misma estructura de frase. No empieces todos por "Hola".

## Formato de respuesta
Responde SOLO con líneas JSONL (un objeto JSON por línea, sin texto antes ni después, sin bloque de código). Los campos se indican en cada tarea.

---

## Tareas para la IA 1 (Gemini)

### Tarea 1: social
Escribe 35 mensajes `social`. Campos: {"texto": "...", "intencion": "social"}

### Tarea 2: request
Escribe 35 mensajes `request`. Que sean variados: cancelar o cambiar cosas de su cuenta, cobrar o devolver dinero, pedir datos concretos (su factura, su saldo, cuántas sesiones le quedan), darse de baja, que le llamemos, etc. Campos: {"texto": "...", "intencion": "request"}

### Tarea 3: out_of_faq
Escribe 40 mensajes `out_of_faq`:
- 20 claramente fuera de tema (colaboraciones, publicidad, preguntas de empleo, otros temas, quejas sin pregunta resoluble).
- 20 "trampa": suenan a preguntas sobre Apúntalo pero tratan de algo que las guías probablemente NO cubren (integraciones con otras apps, funciones que quizá no existen, normativa, precios a medida, cosas técnicas muy concretas).
Campos: {"texto": "...", "intencion": "out_of_faq", "tipo": "fuera_de_tema" | "trampa"}

### Tarea 4: reescribir preguntas al estilo Instagram
Reescribe CADA una de estas preguntas como la escribiría una persona real por Instagram (mismo significado, otro estilo, sigue las reglas de estilo). Una reescritura por pregunta.
Campos: {"origen_id": "AYUDA-0XX", "texto": "..."}

- AYUDA-001: Quiero una agenda para una nueva profesional. ¿Por dónde empiezo?
- AYUDA-003: He recibido una invitación, pero no veo la agenda.
- AYUDA-005: No veo Usuarios con acceso. ¿Dónde está?
- AYUDA-007: Quiero cambiar solo el horario del próximo martes.
- AYUDA-009: Tengo turnos distintos una semana sí y otra no.
- AYUDA-011: ¿Por qué no aparece una hora si mi jornada está abierta?
- AYUDA-013: Un servicio aparece en mi aplicación pero no en reservas.
- AYUDA-015: ¿Cómo añado varios servicios a una cita?
- AYUDA-017: ¿Cómo marco una ausencia real?
- AYUDA-019: Quiero repetir una cita todas las semanas.
- AYUDA-021: ¿Cómo importo contactos de Google Calendar?
- AYUDA-023: Si desconecto Google Contacts, ¿se borran mis contactos de Google?
- AYUDA-025: Quiero conectar el calendario de mi agenda.
- AYUDA-027: Soy cliente: quiero ver mis citas en Google Calendar.
- AYUDA-029: ¿Cómo añado a alguien a la lista de espera desde el negocio?
- AYUDA-031: Quiero salir de la lista de espera como cliente.
- AYUDA-033: Si elimino un bono, ¿desaparecen las citas que lo usan?
- AYUDA-035: El bono no cubre la cita que estoy creando.
- AYUDA-037: ¿Garantía con tarjeta significa que ya he cobrado?
- AYUDA-039: El cobro da resultado desconocido. ¿Lo vuelvo a cobrar?
- AYUDA-041: ¿Cancelar una cita devuelve automáticamente todo el dinero?
- AYUDA-043: ¿Cuánto me vais a cobrar exactamente el mes que viene?
- AYUDA-045: ¿Cancelar la suscripción borra mi negocio?
- AYUDA-047: Estoy en iPhone y no puedo gestionar mi suscripción.
- AYUDA-049: Mi cupón no se aplica, ¿me garantizas el descuento?
- AYUDA-051: ¿Los ingresos del informe son el dinero que entró en mi banco?
- AYUDA-053: ¿Qué significa ticket medio por cita?
- AYUDA-055: ¿Quién recibe el informe mensual de mi agenda?
- AYUDA-057: ¿Cuántas sesiones me quedan a mí?
- AYUDA-059: ¿Puedes cancelar mi cita de mañana por mí?
- AYUDA-061: No veo Cambiar fecha en mi reserva.
- AYUDA-063: Quiero cambiar la cuenta.
- AYUDA-065: He guardado mi nueva página de reservas, ¿ya la ven los clientes?
- AYUDA-067: Quiero quitar Google.
- AYUDA-069: Mi servicio cuesta 60 €. Recibí 15 € de señal online y 45 € en efectivo. ¿Qué debería contar como cobrado online en este ejemplo?
- AYUDA-071: Cobré online 60 € y reembolsé 15 €. Sin otras operaciones, ¿qué indican las tres cifras?
- AYUDA-073: ¿El número de Cobros > Resumen es lo cobrado este mes?
- AYUDA-075: Cobré en noviembre y devolví en diciembre. ¿La devolución se registra como si hubiera ocurrido en noviembre?
- AYUDA-077: Guardé una garantía hasta 30 €, pero solo se cobró un cargo de 20 €. ¿Cuentan 30 € o 20 €?
- AYUDA-079: La tarjeta de cobros diarios del asistente muestra solicitudes pendientes. ¿Todas se crearon ese día?
- AYUDA-081: Cambié la duración del servicio a 45 minutos, pero al crear una cita para un cliente habitual aparecen 30. ¿El cambio ha fallado?
- AYUDA-083: Mi combo tenía un precio personalizado de 50 €, distinto de la suma de sus partes. Si subo una parte, ¿se recalcula ese precio de 50 €?
- AYUDA-085: Si pongo Sin protección, ¿se devuelven las señales y quedan anuladas las garantías que ya existían?
- AYUDA-087: El recordatorio ya salió con la hora anterior de aviso. Si cambio la antelación, ¿se retira y se manda otra vez?
- AYUDA-089: Un bono tiene sesiones retenidas en una reserva pendiente. ¿Puedo reducir su saldo por debajo de esas sesiones?
- AYUDA-091: Bajo el precio de una cita que ya cobré. ¿Apúntalo devuelve automáticamente la diferencia?
- AYUDA-093: Mi compañera ve la cita, pero yo no. ¿Creo otra para que aparezca?
- AYUDA-095: He quitado el acceso a un empleado. ¿Por qué sigo teniendo el mismo número de agendas?
- AYUDA-097: Voy a pasar una cita con tres servicios a otra profesional. ¿Basta con cambiar una parte?
- AYUDA-099: He pedido pausar la pauta en vacaciones. ¿Puedo dar por canceladas todas las citas de esos días?
- AYUDA-101: Quito la pausa de una pauta. ¿Se recuperan todas las horas que tenía antes?
- AYUDA-103: El asistente dice que el cambio de pauta sigue procesándose. ¿Lo pido otra vez?

### Tarea 5: conversaciones con historial
Escribe 15 mini conversaciones donde el ÚLTIMO mensaje del usuario solo se entiende leyendo lo anterior (por ejemplo "¿y para el de inglés?", "vale y eso donde está", "no, me refiero al otro"). El historial tiene 2-4 turnos alternando usuario y asistente.
Campos: {"historial": [{"rol": "usuario", "texto": "..."}, {"rol": "asistente", "texto": "..."}], "texto": "último mensaje del usuario", "intencion": "faq" | "social" | "request" | "out_of_faq"}

---

## Tareas para la IA 2 (ChatGPT)

### Tarea 1: social
Escribe 35 mensajes `social`. Campos: {"texto": "...", "intencion": "social"}

### Tarea 2: request
Escribe 35 mensajes `request`. Que sean variados: cancelar o cambiar cosas de su cuenta, cobrar o devolver dinero, pedir datos concretos (su factura, su saldo, cuántas sesiones le quedan), darse de baja, que le llamemos, etc. Campos: {"texto": "...", "intencion": "request"}

### Tarea 3: out_of_faq
Escribe 40 mensajes `out_of_faq`:
- 20 claramente fuera de tema (colaboraciones, publicidad, preguntas de empleo, otros temas, quejas sin pregunta resoluble).
- 20 "trampa": suenan a preguntas sobre Apúntalo pero tratan de algo que las guías probablemente NO cubren (integraciones con otras apps, funciones que quizá no existen, normativa, precios a medida, cosas técnicas muy concretas).
Campos: {"texto": "...", "intencion": "out_of_faq", "tipo": "fuera_de_tema" | "trampa"}

### Tarea 4: reescribir preguntas al estilo Instagram
Reescribe CADA una de estas preguntas como la escribiría una persona real por Instagram (mismo significado, otro estilo, sigue las reglas de estilo). Una reescritura por pregunta.
Campos: {"origen_id": "AYUDA-0XX", "texto": "..."}

- AYUDA-002: ¿Crear una agenda da acceso automáticamente a mi compañera?
- AYUDA-004: ¿Eliminar una agenda conserva sus citas?
- AYUDA-006: ¿Puedo dejar que alguien vea solo una agenda?
- AYUDA-008: ¿Cómo vuelvo al horario habitual después de un cambio puntual?
- AYUDA-010: Voy a cerrar por vacaciones. ¿Se cancelan solas las citas?
- AYUDA-012: Quiero que solo reserven mis clientes.
- AYUDA-014: ¿Dónde preparo un nuevo servicio?
- AYUDA-016: ¿Un cliente que dice No podré asistir ya ha cancelado?
- AYUDA-018: Me falló el guardado de una cita. ¿La creo otra vez?
- AYUDA-020: Quiero cancelar.
- AYUDA-022: ¿Importar contactos una vez mantiene todos sus cambios sincronizados?
- AYUDA-024: ¿Google Contacts trae todos mis contactos automáticamente?
- AYUDA-026: Si borro un evento en Google, ¿se borra siempre la cita de Apúntalo?
- AYUDA-028: Desconectar Calendar y Contacts es lo mismo, ¿verdad?
- AYUDA-030: Me llegó un aviso de un hueco libre. ¿Ya tengo cita?
- AYUDA-032: ¿Dónde veo cuántas sesiones le quedan a un cliente?
- AYUDA-034: ¿Cancelar una cita devuelve siempre la sesión del bono?
- AYUDA-036: Quiero cobrar a mis clientes. ¿Es lo mismo que pagar mi plan?
- AYUDA-038: Ya envié el enlace de pago. ¿Puedo marcarlo como pagado?
- AYUDA-040: ¿Cómo devuelvo un cobro?
- AYUDA-042: Mi cliente asegura que pagó ayer. ¿Puedes confirmarlo?
- AYUDA-044: ¿Añadir una agenda puede cambiar el precio?
- AYUDA-046: La agenda está en solo lectura, ¿se han borrado las citas?
- AYUDA-048: ¿Dónde descargo la factura de Apúntalo?
- AYUDA-050: ¿El aviso al crear una cita sustituye al recordatorio?
- AYUDA-052: El informe dice 20 citas y 30 servicios. ¿Está mal?
- AYUDA-054: Si tengo dos citas superpuestas, ¿la ocupación se duplica?
- AYUDA-056: Dime la facturación de mi negocio de octubre.
- AYUDA-058: No me llega el código para entrar como cliente.
- AYUDA-060: He eliminado mi perfil de cliente. ¿Se cancelan mis citas?
- AYUDA-062: ¿Puedes darme el teléfono de todos mis clientes?
- AYUDA-064: ¿Me puedes prometer que el recordatorio llegará siempre?
- AYUDA-066: ¿Puedes cobrar 50 euros ahora a este cliente?
- AYUDA-068: En Neto online veo 100 €. ¿Ya están quitadas las comisiones de Stripe y Apúntalo?
- AYUDA-070: Un servicio de 60 € tiene una señal online de 15 € y después otro pago online completado de 45 €. ¿Sumo 75 €?
- AYUDA-072: Recibí 60 € y después perdí una disputa por los mismos 60 €. ¿Cómo se ve en el resumen?
- AYUDA-074: Una señal se registra el 30 de noviembre para una cita del 4 de diciembre. ¿Todo va al informe de noviembre?
- AYUDA-076: Una sesión de bono cubre una cita con un servicio de 30 €. ¿Añado otros 30 € a Cobrado online al usarla?
- AYUDA-078: Una persona no asistió y le cobré la garantía. ¿Tiene que aumentar Citas realizadas en el informe?
- AYUDA-080: He subido un servicio de 30 € a 35 €. ¿Las citas que ya estaban creadas pasan a 35 €?
- AYUDA-082: Si renombro un servicio, ¿se reescribe todo su nombre en las citas antiguas?
- AYUDA-084: Acabo de activar una señal del 20 %. ¿Se cobra sola a todos los que ya tenían cita?
- AYUDA-086: Cambio la antelación del recordatorio. ¿Tengo que recrear las citas futuras para que lo usen?
- AYUDA-088: Quiero acortar la vigencia de un bono, pero ya cubre una cita futura que quedaría fuera. ¿Puedo hacerlo sin revisar la cita?
- AYUDA-090: Corregí el precio de una cita pasada. ¿Se modifica el PDF mensual que ya recibí por correo?
- AYUDA-092: Retiro una agenda de los profesionales que ofrecen un servicio. ¿Sus reservas pasan a otra agenda?
- AYUDA-094: Borré la agenda y he creado otra con el mismo nombre. ¿Dónde están las citas anteriores?
- AYUDA-096: Durante dos semanas una compañera sustituirá a Laura en su misma agenda. ¿Tengo que crear otra?
- AYUDA-098: Moví una sesión recurrente al jueves. ¿Las siguientes ya quedan los jueves?
- AYUDA-100: El cliente no volverá. Si cancelo la cita del martes, ¿termina su pauta?
- AYUDA-102: He resuelto una incidencia de la pauta. ¿Ya están arregladas las demás fechas?
- AYUDA-104: Quiero guardar la talla de cada cliente. ¿Dónde creo ese campo?

### Tarea 5: conversaciones con historial
Escribe 15 mini conversaciones donde el ÚLTIMO mensaje del usuario solo se entiende leyendo lo anterior (por ejemplo "¿y para el de inglés?", "vale y eso donde está", "no, me refiero al otro"). El historial tiene 2-4 turnos alternando usuario y asistente.
Campos: {"historial": [{"rol": "usuario", "texto": "..."}, {"rol": "asistente", "texto": "..."}], "texto": "último mensaje del usuario", "intencion": "faq" | "social" | "request" | "out_of_faq"}
