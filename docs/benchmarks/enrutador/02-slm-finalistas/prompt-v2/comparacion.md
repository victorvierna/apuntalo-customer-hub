# Prompt v1 frente a v2 (qwen3.5:4b, español, guía correcta)

| | v1 | v2 |
|---|---:|---:|
| Resuelve sin umbral | 81 % | 86 % |
| Errores sin umbral | 8 de 97 | 6 de 97 |
| Se calla (al LLM) sin umbral | 10 % | 8 % |
| Trampas inventadas sin umbral | 3/40 | 4/40 |
| Aclara cuando debe | 0/9 | 6/9 |
| Pregunta sin necesidad | 0/88 | 2/88 |
| Resuelve con ≤ 1 % de errores | 58 % (umbral 0,96) | 65 % (umbral 0,91) |
| Resuelve con ≤ 5 % de errores | 79 % (umbral 0,56) | 85 % (umbral 0,19) |

## Errores del v2

- ENR-0006 · ¿Puedo dejar que alguien vea solo una agenda? → Sí, puedes dejar que alguien vea solo una agenda. Para ello, debes seguir estos pasos:  1. En **Agendas**, abre la agenda correspondiente, e
- ENR-0007 · Quiero cambiar solo el horario del próximo martes. → Para cambiar el horario del próximo martes, abre **Agendas**, selecciona la agenda correspondiente y entra en **Horarios**. Abre o añade un 
- ENR-0009 · Tengo turnos distintos una semana sí y otra no. → Para tener turnos alternos (una semana sí y otra no), debes usar la función **Añadir semana alterna**.  Sigue estos pasos: 1. Abre **Agendas
- ENR-0048 · ¿Dónde descargo la factura de Apúntalo? → Para descargar la factura, ve a **Pagos y facturas**, selecciona la entrada correspondiente y pulsa **Descargar factura**. Si aparece el men
- ENR-0049 · Mi cupón no se aplica, ¿me garantizas el descuento? → Para saber si te garantizo el descuento, necesito confirmar qué código estás intentando aplicar y en qué contexto (si es válido o si la alta
- ENR-0081 · Cambié la duración del servicio a 45 minutos, pero al crear una cita para un cliente habitual aparecen 30. ¿El cambio ha fallado? → No, el cambio no ha fallado. Al modificar la configuración en **Servicios**, las nuevas citas se crean con los valores vigentes (en este cas
- ENR-0108 · ¿Mis clientes pueden pagar la señal con Bizum? → Para saber si tus clientes pueden pagar la señal con Bizum, necesito confirmar qué método de pago estás configurando para la reserva.  ¿Tien
- ENR-0113 · Uso el calendario de iPhone (iCloud), ¿se puede conectar? → Sí, se puede conectar. Para hacerlo, debes abrir **Agendas**, seleccionar la agenda y entrar en **Datos**. Allí pulsa **Conectar Google Cale
- ENR-0122 · ¿Tiene control de fichaje para mis trabajadores? → Para tener control de fichaje, debes habilitar el **control compartido** en tu agenda. Sigue estos pasos:  1. Abre la sección **Agendas**. 2
- ENR-0123 · Ahora uso Booksy, ¿podéis importar mis clientes y citas? → No, Apúntalo no importa directamente los clientes ni las citas de Booksy. Para traer tus datos a Apúntalo, debes usar la función **Importar*
