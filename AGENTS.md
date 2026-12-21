# AGENTS.md — Reglas del repo nas-a-demanda

> Ley del repo. Si una idea nueva contradice algo de aquí, se discute con el dueño ANTES de hacerla.
> Porqués y contexto: [DECISIONES.md](DECISIONES.md).

## §1 Stack fijo
- **podman rootless + quadlets** (`stack/*.container`), como el usuario normal. Nada de Docker Compose ni root.
- **Panel:** Python 3, **solo librería estándar** (`http.server`). Sin pip, sin frameworks. Sirve también el
  **Tablero** (`/`), encender/apagar (`/servicios`) y la guía (`/ayuda`): HTML simple en `panel/`, sin compilar.
  Nada de Homepage ni otro tablero en contenedor (retirado 2026-12-21, ver DECISIONES).
- Servicios que no son contenedores → `systemd/` (de usuario) o `sistema/` (de sistema, solo si exige privilegio).

## §2 Arranque a demanda (inviolable)
- Por defecto, con la PC arranca **solo** el Panel. Un servicio nuevo **no** lleva `[Install]` activo;
  se agrega a `GRUPOS` en `panel/panel.py` (orden de `units` = orden de arranque; se apaga al revés) con su
  campo `app` (el nombre de la aplicación) y `acceso`.
- `"discos"` lista los discos que usa (claves de `discos` en `panel/config.json`): el Panel no lo enciende
  si falta uno, y un disco no definido cuenta como faltante.
- **Arranque automático = opcional y por servicio**, nunca el default: un `systemd/<servicio>-autoarranque.service`
  que **espera a que el disco esté montado** antes de encender (o, para algo que no usa disco montado por
  la sesión, un `[Install]` comentado en su quadlet). El campo `auto` de `GRUPOS` nombra esa unidad; la
  etiqueta "arranca con la PC" se lee de systemd, no de una lista escrita.
- Lo opcional aparece solo si su variable existe: Nextcloud con `NEXTCLOUD_URL`, VM/Guacamole con `VM_NOMBRE`.

## §3 Dónde vive cada cosa
- **Archivos** → disco de datos (`~/nas/datos`). **Configuración y bases de datos** → `appdata/`, en el disco
  del sistema. La BD de Immich **jamás** en NTFS/exFAT/FAT.
- Direcciones y secretos → **solo** `.env`. Las páginas del Panel no llevan IPs escritas: las piden a
  `/api/estado` (bloque `red`). Un contenedor no recibe el `.env` completo: solo las variables que usa
  (`PodmanArgs=--env X=${VAR}` + `EnvironmentFile=` en `[Service]`).
- Lo de cada casa (discos, personas y qué ve cada una, ajustes de acceso) → `panel/config.json` (fuera de git);
  en git solo `panel/config.example.json` con personas de ejemplo. `config.json` no puede cambiar `units` ni `url`.
- Rutas en quadlets con `%h/nas`; el repo se clona en `~/nas`.

## §4 Privacidad (el repo es una PLANTILLA pública)
- Ningún valor de una instalación real en git: IPs, nombres de red/equipos, usuarios, claves, nombres de disco.
  Va una `${VARIABLE}` (plantillas), una lectura de `.env` (código) o un valor de ejemplo
  (`192.168.1.50`, `100.64.0.1`, `mi-nas.tu-red.ts.net`, `cambia-esto`).
- Lo hace cumplir `scripts/verificar-sin-datos-personales.sh` (pre-commit; instálalo con `--instalar`) con
  dos capas: reglas generales + `privado/patrones-personales.txt`, que solo existe en tu máquina.

## §5 Expuesto a internet
- Solo Nextcloud, y solo por **Tailscale Funnel** (escucha en `127.0.0.1`), con 2FA obligatorio y
  `trusted_proxies` puesto (docs/nextcloud.md). Nada más se publica así; jamás puertos abiertos en el módem.
- El Panel (y con él el Tablero y la guía) pide login en todas sus páginas; solo `/salud` y `/salud/vm` no.

## §6 Verificar antes de cerrar un cambio
- `python3 -m unittest discover -s tests -v` verde.
- `bash -n` en los `.sh`; `scripts/verificar-sin-datos-personales.sh` verde.
- Un cambio al Panel o a un quadlet se prueba en una instalación real antes de llamarlo listo.

## §7 Git
- Ramita desde `develop` → PR con squash a `develop`. Nunca push a `develop`/`main`; `main` es solo para releases.
