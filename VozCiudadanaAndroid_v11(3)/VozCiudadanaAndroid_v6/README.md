# Voz Ciudadana — prototipo Android + backend MVP

La app Android sigue siendo una demostración local; el backend en `backend/` implementa un servicio de votación evaluable, pero todavía no está conectado a la interfaz Android. No usar con datos personales ni para decisiones oficiales.

El backend verifica correo, usa contraseñas derivadas con PBKDF2, tokens de sesión firmados, tiempo del servidor, restricción única de voto por cuenta y propuesta, resultados tras el cierre y auditoría encadenada. **No verifica ciudadanía ni DNI** y no se conecta al Congreso. Consulte `backend/README.md`.

## Compilar APK en GitHub Actions

El repositorio incluye `.github/workflows/android-apk.yml`. Sube el contenido del proyecto a un repositorio GitHub y ejecuta **Actions → Build Android APK → Run workflow** (o haz push a `main`/`master`). Al finalizar, descarga el artefacto `VozCiudadana-debug-apk` y extrae `app-debug.apk`.

Este flujo genera un APK de depuración, no una versión firmada para publicar. La app actual sigue siendo un prototipo local; esta compilación no conecta automáticamente el backend ni habilita votaciones reales.
