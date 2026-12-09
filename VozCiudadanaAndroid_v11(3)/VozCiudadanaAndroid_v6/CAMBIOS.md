# Cambios 0.7.0 (backend MVP)

- Añadido backend FastAPI con registro, verificación de correo, inicio de sesión y tokens de sesión firmados.
- Contraseñas derivadas con PBKDF2-SHA256; no se guardan en texto plano.
- El servidor determina inicio/cierre de votación; no confía en el reloj del móvil.
- Restricción de base de datos para impedir más de un voto por cuenta y propuesta.
- Resultados bloqueados hasta el cierre.
- Auditoría con encadenamiento de hashes y endpoint de comprobación.
- Documentadas las limitaciones: correo verificado no equivale a ciudadanía, backend no integrado con Android, sin conexión oficial al Congreso, SQLite y modo desarrollo no aptos para producción.

No se ha compilado ni probado la app Android. El backend requiere instalación de dependencias y pruebas de despliegue; es un MVP, no un sistema electoral de producción.
