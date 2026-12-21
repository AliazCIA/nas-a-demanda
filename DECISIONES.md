# Decisiones

Qué se decidió y por qué. Cada una nació de un problema real al armar el NAS (septiembre de 2026).

## Arquitectura

- **Todo a demanda, salvo el Panel.** El disco de datos externo lo monta la sesión gráfica, *después*
  de que arrancan los servicios de usuario: un servicio que arranca solo encontraría la carpeta vacía y
  escribiría en el disco del sistema o fallaría en silencio. Además la PC es de uso diario y no debe
  gastar RAM en lo que no se usa (Immich solo, ~2.5 GB).
- **El Panel verifica el disco por dispositivo, no por ruta.** "Montado" = `~/nas/datos` resuelve a un
  directorio de *otro* sistema de archivos que `$HOME`. Una carpeta vacía en el mismo disco no cuenta.
- **podman rootless + quadlets** en vez de Docker Compose: cada servicio es una unidad de systemd del usuario
  (`systemctl --user start immich-server`), así el Panel enciende y apaga sin root y sin socket de Docker.
- **Panel en Python sin dependencias:** nada que instalar ni actualizar; un archivo y una página.
- **`appdata/` en el disco del sistema:** la documentación de Immich prohíbe su base de datos en NTFS
  ("It will not work on any filesystem formatted in NTFS or ex/FAT/32").
- **Un solo `.env`** como fuente de verdad de direcciones y claves; lo de cada casa (discos, personas) en
  `panel/config.json`. Ningún contenedor recibe el `.env` completo.
- **FileBrowser Quantum** (`gtsteffaniak/filebrowser`) en vez del File Browser original, que está archivado.

## Tablero

- **2026-12-21 · Tablero propio en el Panel en vez de Homepage.** Homepage solo daba mosaicos de texto: al
  rediseñarlo se sintió como "solo más botones". Se pidió una vista **por persona** (qué usa cada quien y con
  qué cuenta), un **mapa de desde dónde funciona** cada cosa (casa / Tailscale / internet) y **botones que
  abren o encienden** — Homepage no puede encender nada ni saber qué usa cada persona. El Panel ya tenía el
  estado real (systemd, discos), así que el Tablero pasó a ser su página `/` (y responde también en el `:3000`
  de siempre). Ventajas: un contenedor menos, un solo login, sin `tablero.env` ni `siteMonitor` desde un
  contenedor. Costo: el HTML es nuestro (sin widgets ni íconos de catálogo).
- **Lo de cada casa en `panel/config.json`**, no en el código: así la plantilla trae personas de ejemplo y
  cada quien pone las suyas sin tocar `panel.py` (ni arriesgarse a mandar sus nombres a git).
- **"¿El Windows está listo?" es solo un indicador.** RDP no es HTTP, así que el Panel expone
  `/salud/vm`: 200 si la VM está encendida **y** su puerto 3389 ya acepta conexiones (Windows tarda en
  arrancar). Un botón que abriera RDP no sirve: `rdp://` en Chrome de Android queda bloqueado.

## VM de Windows

- La VM vive en la NAT de libvirt (no se ve desde la LAN). `sistema/rdp-vm.service` la publica con `socat`
  en el 3389 de la PC — es de sistema porque un puerto < 1024 exige privilegio.
- **Guacamole** como respaldo: la VM dentro del navegador, sin instalar app.

## Arranque automático opcional

- **2026-12-21 · Autoarranque por servicio (Samba, Immich, Nextcloud), sin romper el "a demanda" por defecto.**
  Lo que se usa a diario (subir fotos del cel, carpetas de red) no debe depender de acordarse de prenderlo.
  Cada servicio tiene su unidad opcional (`systemd/*-autoarranque.service`) que **espera a que el disco esté
  montado** — la misma regla del Panel — antes de encender, porque la sesión gráfica monta el disco después de
  los servicios de usuario. Viene desactivada; se activa con `systemctl --user enable`. El Panel lee de
  systemd si está activa ("arranca con la PC"), en vez de una lista escrita que se desincroniza.

## Acceso desde fuera

- **Solo Tailscale; nunca abrir puertos en el módem.** El Panel desde fuera va por `tailscale serve`
  (HTTPS con certificado real, solo dentro de la red Tailscale).
- **Tailnet Lock** activo: solo entran equipos firmados por uno de confianza; por eso no hace falta otra
  contraseña delante del Tablero.
- **Nextcloud, la excepción sin VPN (opcional):** para usar archivos fuera de casa sin prender nada en el
  aparato. Va por **Tailscale Funnel** (sin puertos en el módem, certificado real), escucha solo en
  `127.0.0.1`, con 2FA obligatorio y freno de fuerza bruta con la IP real (`trusted_proxies`). Lo demás no se publica.
- En la PC Tailscale queda **siempre** prendido: apagarlo desde el Panel estando fuera te dejaría sin forma de volver.

## Pendientes conocidos

- Un solo disco **no es respaldo**: falta una segunda copia.
- La biblioteca de fotos de Immich en NTFS funciona, pero la documentación recomienda un sistema de archivos Unix.
- En la LAN el Panel va por HTTP en claro (Basic auth); desde fuera ya va por HTTPS.
