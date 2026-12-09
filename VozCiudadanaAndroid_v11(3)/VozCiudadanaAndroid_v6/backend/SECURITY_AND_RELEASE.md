# Seguridad y puesta en marcha — estado real

Este repositorio es un prototipo de aprendizaje. No es una plataforma electoral, no verifica ciudadanía y no debe recibir votos vinculantes.

## Ejecutar pruebas

```sh
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
pytest -q
```

Las pruebas cubren verificación de correo en modo de desarrollo, autenticación, voto único por cuenta/propuesta, ventanas de voto, ocultación de resultados y verificación del encadenamiento de auditoría. No equivalen a una auditoría de seguridad ni a pruebas de carga.

## Ejecutar en local con Docker

`docker compose up --build` desde esta carpeta. El compose enlaza únicamente a `127.0.0.1`; no lo expongas a Internet. El secreto incluido es local y no debe reutilizarse.

## Bloqueos antes de cualquier piloto real

1. Integrar un proveedor autorizado de identidad/ciudadanía con minimización de datos y evaluación legal (RGPD/LOPDGDD y normativa electoral aplicable). No recopilar DNI por un formulario propio.
2. Configurar envío real de correo, enlaces HTTPS de un solo uso y límites de intentos; hoy el token de verificación solo se devuelve en desarrollo.
3. Conectar Android a un endpoint HTTPS de despliegue. La app actual sigue siendo demo local y no consume esta API.
4. Migrar SQLite a PostgreSQL u otra base gestionada; añadir migraciones, backups probados, rate limiting, alertas, gestión/revocación de sesiones y recuperación de cuenta.
5. Definir operación administrativa con control de acceso fuerte para crear propuestas y horarios; actualmente no hay endpoints administrativos.
6. Revisión independiente de seguridad, privacidad, accesibilidad y cumplimiento; pruebas de concurrencia y recuperación ante fallos.
7. Para resultados auditables, publicar compromisos/huellas fuera del servidor y someter el diseño a auditoría independiente. La cadena local de hashes no impide que un administrador reescriba toda la base.

No se debe desplegar en producción hasta completar y verificar estos puntos.
