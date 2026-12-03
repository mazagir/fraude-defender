# Backups y restauración

## Regla principal
**Supabase Free no incluye backups automáticos.** El respaldo depende de este procedimiento.

## Crear un backup
Ejecuta `.\scripts\backup.ps1`.

- Usa Docker con `postgres:17`.
- Lee `backend\.env` sin imprimir credenciales.
- Guarda en `%USERPROFILE%\AgielShieldBackups`, fuera del repositorio.
- Verifica el archivo con `pg_restore --list`.
- Retención por defecto: 30 días.

## Probar una restauración
Ejecuta:

`.\scripts\restore_test.ps1 -DumpPath "agielshield_prod_AAAAAMMDD_HHMMSS.dump"`

Resultado esperado: `TablasPublic >= 1` y las tablas `users`, `fraud_reports`, `scan_history`, `audit_logs`, `alembic_version`.

## Frecuencia recomendada
- Antes de migraciones o despliegues importantes.
- Al menos una vez al día si hay usuarios reales.
- Conservar 30 días.

## Restauración real
1. Abrir una ventana de mantenimiento.
2. Crear una base destino vacía.
3. Restaurar con `pg_restore` usando la URL de destino, sin guardarla en el repositorio.
4. Verificar conteos de `users`, `fraud_reports` y `scan_history`.
5. Actualizar `SUPABASE_DATABASE_URL` en Render.
6. Reiniciar el servicio y probar `/health`.
7. Revisar logs y Sentry.

## Limitaciones
- El backup es manual; Supabase Free no tiene backups automáticos.
- RPO: hasta 24 horas si se hace a diario.
- RTO objetivo: menos de 30 minutos.