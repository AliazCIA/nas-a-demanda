# Bitácora — nas-a-demanda

> Append-only con `>>`, una línea por entrada (`merge=union`). Qué se hizo, qué falló, cómo se corrigió.

- 2026-10-06 · Repo creado como plantilla pública a partir de una instalación real: Panel parametrizado por `.env` (VM opcional, nombre de disco), Guacamole pasado de `podman generate systemd` a quadlets (`nas-guacd`/`nas-guacamole`), Tablero como plantillas con `${VARIABLES}` que `instalar.sh` llena una vez, `HOMEPAGE_ALLOWED_HOSTS` movido a `tablero.env`, 10 pruebas del Panel, pre-commit de datos personales adaptado de AdminGastos.
- 2026-12-21 · Rama `feat/tablero-propio`: Tablero propio del Panel (`/` inicio por persona + mapa casa/Tailscale/internet, `/servicios`, `/ayuda`) en vez de Homepage; lo de cada casa en `panel/config.json`; `/api/estado` con bloque `red`; bitácora de encendidos; Nextcloud opcional (Funnel, 2FA) + cron; autoarranques opcionales de Samba e Immich; 10 → 26 pruebas.
