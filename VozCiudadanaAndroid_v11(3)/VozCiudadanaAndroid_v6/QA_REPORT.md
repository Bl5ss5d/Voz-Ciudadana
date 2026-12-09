# Informe de comprobación — Voz Ciudadana (paquete 0.9)

Fecha: 2026-12-09

## Verificaciones ejecutadas

- `python -m compileall -q backend`: correcto.
- `pytest -q backend/tests`: 6 pruebas aprobadas.
- ZIP: generado desde el árbol de proyecto y comprobado con `unzip -t`.

## Qué cubren las pruebas

Registro, verificación de correo en modo de desarrollo, autenticación, rechazo de correo duplicado y contraseña corta, rechazo de token caducado, bloqueo de voto repetido por cuenta/propuesta, rechazo de votación futura, validación de opciones, ocultación de resultados hasta el cierre y verificación de la cadena de auditoría.

## Qué NO se ha verificado

- Compilación Android: no ejecutada; este entorno no tiene Gradle disponible y el proyecto no incluye Gradle Wrapper.
- Pruebas en dispositivo/emulador, accesibilidad, carga, penetración, revisión criptográfica independiente o despliegue: no ejecutados.
- La app Android no consume la API; sigue siendo un prototipo local separado.
- No hay verificación de ciudadanía/DNI, integración con servicios oficiales, proveedor de correo real, recuperación de cuenta, administración de propuestas ni infraestructura de producción.

## Estado

Prototipo educativo con backend de evaluación. No usar para recoger votos reales ni datos personales. La aprobación de seis pruebas no equivale a ausencia de fallos ni a certificación de seguridad.
