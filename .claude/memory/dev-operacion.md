---
name: dev-operacion
description: Cómo probar, instalar y verificar privacidad en nas-a-demanda sin tocar una instalación real.
metadata:
  type: project
---

# Operación del repo

**Probar sin tocar una instalación real:**
- Panel: `python3 -m unittest discover -s tests -v` — levanta el Panel en un puerto libre contra un `~/nas`
  falso (`NAS_DIR` a un temporal) y sustituye `run` (no llama a systemctl ni virsh de verdad).
- Páginas del Panel (Tablero/servicios/guía) a ojo: `NAS_DIR=<tmp con .env de ejemplo> python3 panel/panel.py`
  con `PANEL_PUERTO`/`PANEL_PUERTOS_EXTRA` libres en ese `.env` (la PC del dueño ya usa 3000/3001). Para capturas
  headless, Chrome no manda la clave de una URL `usuario:clave@` a los `fetch`: pon delante un proxy mínimo que
  agregue el `Authorization`.
- Quadlets: `QUADLET_UNIT_DIRS=<tmp con los .container + nas.network> /usr/libexec/podman/quadlet -dryrun -user`
  (no toca el sistema).
- `bash -n instalar.sh bin/*.sh scripts/*.sh`.
- ❌ NO corras `instalar.sh` en una máquina con instalación viva para "probar": re-enlaza quadlets y reinicia servicios.

**Privacidad antes de commitear (repo público):**
- `scripts/verificar-sin-datos-personales.sh --instalar` una vez por clon (pre-commit).
- Capa 2 = `privado/patrones-personales.txt` (local, gitignoreado): una regex por renglón con la IP, la red
  Tailscale, usuarios, nombre del disco, VM y las CLAVES reales de `.env`. Sin ese archivo solo corre la capa 1.

**Instalación viva vs repo:** el repo se clona en `~/nas`; `.env`, `panel/config.json`, `appdata/` y `datos`
quedan fuera de git, así un clon ES la instalación. `panel/config.json` se copia del ejemplo una sola vez:
cambios posteriores a `config.example.json` no tocan una casa ya configurada.
