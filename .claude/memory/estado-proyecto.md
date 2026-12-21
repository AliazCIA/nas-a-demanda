---
name: estado-proyecto
description: Backlog durable de nas-a-demanda — lee la sección 🧭 BACKLOG al tope.
metadata:
  type: project
---

# Estado del proyecto — nas-a-demanda

> **Aquí empiezas.** Backlog DURABLE del proyecto. Cerrado → `bitacora.md`. Cómo mantenerlo → skill `to-do` / `cerrar-slice`.

## 📌 Dónde estamos (resumen vivo)
Plantilla extraída de una instalación real que funciona (Panel con el Tablero propio, Immich, Syncthing,
FileBrowser, Samba, Nextcloud opcional, VM + Guacamole, Tailscale). Panel cubierto por pruebas (26);
`instalar.sh` solo con `bash -n` — falta correrlo de punta a punta en una máquina limpia.
2026-12-21: rama `feat/tablero-propio` (Tablero propio en vez de Homepage, `panel/config.json`, Nextcloud
opcional, autoarranques) — verificado técnicamente, a revisión del dueño (sin PR aún).

## 🧭 BACKLOG
> **KEY:** `📘` tiene plan · `➖` mecánico · `📝` necesita plan.

### 📬 PRs/MRs abiertos esperando OK
(ninguno abierto)

### 📘+➖ 1 — Abierto a la espera del GO, o de decisión puntual
- 📘 [pending] Probar `instalar.sh` de punta a punta en una máquina/VM limpia (Fedora) y corregir lo que salga.
- 📘 [pending] Que la instalación viva del dueño corra DESDE un clon de este repo (hoy es una copia aparte) — así lo vivo y lo publicado no se separan.
- 📘 [pending] Probar en la instalación real la rama `feat/tablero-propio`: quadlets de Nextcloud SIN `EnvironmentFile=` en `[Container]` (desvío de la instalación real), migración desde Homepage con `instalar.sh` (apaga `nas-tablero`, quita enlaces colgantes), `samba-autoarranque` con la regla de `~/nas/datos` en vez de `mountpoint`.
- ➖ [pending] CI en GitHub Actions: pruebas del Panel + capa 1 del verificador de datos personales + `bash -n`.

### 📝 2 — Abierto pero necesita plan
- Segunda copia de los datos (un solo disco no es respaldo).
- HTTPS del Panel en la LAN (hoy solo desde fuera, por `tailscale serve`).

## 🪦 Deprecated / Fuera por decisión (NO reabrir)
- Homepage como Tablero (retirado 2026-12-21, ver DECISIONES): no puede encender ni mostrar por persona.
- Botón que abra RDP desde el Tablero: `rdp://` queda bloqueado en Chrome Android → solo indicador `/salud/vm`.
- Abrir puertos en el módem: todo lo de fuera va por Tailscale.

## 🧠 Decisiones de arquitectura (con su porqué)
Viven en `DECISIONES.md` (raíz) — no se duplican aquí.
