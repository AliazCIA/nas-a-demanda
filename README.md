# NAS a demanda

Un NAS casero sobre una PC Linux normal, armado con **podman rootless + quadlets**:
fotos (Immich), respaldo de celulares (Syncthing), explorador de archivos (FileBrowser Quantum),
carpetas de red (Samba) y, opcionalmente, Nextcloud (archivos tipo Dropbox) y una VM de Windows.
Todo se usa sin terminal desde **el Panel** (`:3001`, también en `:3000`; Python sin dependencias), que tiene tres páginas:

- **Tablero** (`/`) — la página de entrada: una pestaña por persona con sus servicios (botón *Abrir* o
  *Encender*), un mapa de desde dónde funciona cada cosa (🏠 solo en casa · 🔒 fuera con Tailscale ·
  🌐 desde cualquier lugar), los discos y el uso de la PC.
- **Encender y apagar** (`/servicios`) — cada servicio con su estado, *Encender / Apagar* con confirmación
  y los últimos cambios (quién, cuándo y desde dónde).
- **Guía** (`/ayuda`) — qué es cada cosa, cómo se usa, agregar a una persona, cambiar carpetas y claves.

**La idea central: nada arranca solo salvo el Panel.** Cada servicio se enciende **a demanda** (o, si
lo eliges, con su autoarranque opcional), y el Panel se niega a encender lo que usa un disco si ese disco
no está conectado.
Así una PC de uso diario puede ser NAS sin gastar RAM en lo que no usas, y nada escribe por error en el
disco del sistema. Los porqués están en [DECISIONES.md](DECISIONES.md).

## Cómo se conecta

```mermaid
flowchart LR
    subgraph Fuera["Fuera de casa"]
        Cel["Celular / laptop<br/>con Tailscale"]
    end
    subgraph LAN["Red de casa"]
        Nav["Navegador"]
        Win["Windows App (RDP)"]
    end
    subgraph PC["PC Linux (usuario normal, sin root)"]
        P["Panel :3001 (y :3000)<br/>Tablero · Encender y apagar · Guía<br/>panel.py (systemd --user)"]
        subgraph Demanda["Arrancan desde el Panel (o con su autoarranque opcional)"]
            I["Immich :2283"]
            N["Nextcloud 127.0.0.1:8095<br/>(opcional)"]
            S["Syncthing :8384"]
            F["FileBrowser :8081"]
            B["Samba :445"]
            G["Guacamole :8080"]
            VM["VM Windows<br/>(libvirt, NAT)"]
        end
        R["rdp-vm.service<br/>socat :3389 → VM"]
        AD[("appdata/<br/>config + BD<br/>disco del sistema")]
    end
    D[("Disco externo<br/>~/nas/datos")]

    Nav --> P
    Cel -- "tailscale serve (HTTPS)" --> P
    Inet["Internet<br/>(app Nextcloud)"] -- "tailscale funnel :8443" --> N
    P -- "systemctl --user start/stop" --> Demanda
    P -- "virsh start/shutdown" --> VM
    Win --> R --> VM
    G --> VM
    I & S & F & B & N --> D
    I --> AD
```

## Qué hay en el repo

```
~/nas/                         ← el repo se clona AQUÍ (los quadlets usan %h/nas)
├── stack/        quadlets: un .container por servicio + la red interna "nas"
├── panel/        el Panel: panel.py + inicio.html (Tablero) + index.html (encender/apagar) + ayuda.html (guía)
│                 config.example.json → cópialo a config.json: tus discos y tus personas
├── systemd/      servicios de usuario: el Panel, el organizador de fotos, cron de Nextcloud y autoarranques opcionales
├── sistema/      servicio de SISTEMA opcional: publica el RDP de la VM en la red de casa
├── plantillas/   config inicial de FileBrowser, Samba y Guacamole
├── bin/          claves.sh (muestra tus usuarios/claves) · organizar-por-fecha.sh (vista de fotos)
├── scripts/      verificar-sin-datos-personales.sh (pre-commit: tus datos no llegan a git)
├── tests/        pruebas del Panel
├── docs/         guías: el Tablero, acceso desde fuera, Nextcloud, VM de Windows
├── .env.example  tus direcciones y claves (cópialo a .env — nunca se sube)
└── instalar.sh   instala/actualiza, idempotente

Lo que crea la instalación y NO va a git:
├── .env                     tus valores y secretos
├── panel/config.json        tus discos, tus personas y qué ve cada una
├── appdata/                 configuración y BASES DE DATOS (siempre en el disco del sistema)
└── datos -> /ruta/al/disco  enlace a la carpeta del disco externo
```

## Requisitos

- Linux con systemd y **podman ≥ 4.4** (quadlets). Probado en Fedora.
- `python3` (el Panel no usa paquetes externos).
- Un disco de datos montado (externo o interno). **La base de datos de Immich NO puede vivir en NTFS/exFAT/FAT**
  — por eso `appdata/` va en el disco del sistema y solo los archivos van al disco de datos.
- Opcional: libvirt + una VM de Windows; `socat` para el relay RDP; [Tailscale](https://tailscale.com) para
  entrar desde fuera (y Funnel para Nextcloud); Cockpit; Portainer si además usas Docker.

## Instalación

```bash
git clone https://github.com/AliazCIA/nas-a-demanda.git ~/nas
cd ~/nas
./instalar.sh                 # 1.ª vez: crea .env y samba.env y se detiene
$EDITOR .env appdata/samba/samba.env
ln -sfn /ruta/al/disco/NAS ~/nas/datos   # carpeta del disco de datos (con fotos/, archivos/, dispositivos/)
./instalar.sh                 # enlaza los quadlets, crea panel/config.json y deja arriba el Panel
$EDITOR panel/config.json     # tus discos y tus personas; luego: systemctl --user restart nas-panel
```

Después entra a `http://<NAS_IP>:3001` (o `:3000`) y enciende lo que uses. Para ver tus claves:
`~/nas/bin/claves.sh`.

**¿Venías del Tablero de Homepage?** `./instalar.sh` lo apaga y quita su enlace; el Panel toma su lugar
en el `:3000`. Tu `tablero.env` y `appdata/homepage/` quedan sin uso: bórralos cuando quieras.

- **VM de Windows (opcional):** [docs/vm-windows.md](docs/vm-windows.md).
- **Acceso desde fuera de casa (Tailscale, sin abrir puertos):** [docs/acceso-remoto.md](docs/acceso-remoto.md).
- **Nextcloud (opcional, archivos desde fuera sin VPN):** [docs/nextcloud.md](docs/nextcloud.md).
- **El Tablero: personas, discos y qué ve cada quien:** [docs/tablero.md](docs/tablero.md).

## Uso diario

| servicio | para qué | dirección | arranca con la PC |
|---|---|---|---|
| Panel (Tablero, encender/apagar, guía) | página de entrada y control de todo lo de abajo | `http://<NAS_IP>:3001` (y `:3000`) | **sí** |
| Immich | biblioteca de fotos y video | `:2283` | opcional (`immich-autoarranque`) |
| Nextcloud (opcional) | archivos tipo Dropbox, desde fuera sin VPN | `NEXTCLOUD_URL` | opcional (`[Install]` del quadlet) |
| Syncthing | respaldo continuo de celulares y laptops | `:8384` | no |
| FileBrowser Quantum | explorador de archivos web | `:8081` | no |
| Samba | carpetas de red (`\\<NAS_IP>`) | `:445` | opcional (`samba-autoarranque`) |
| VM de Windows | escritorio por RDP | `<NAS_IP>:3389` | no |
| Guacamole | la VM dentro del navegador | `:8080/guacamole` | no |

**Mientras un servicio esté apagado, no hace su trabajo**: con Immich apagado el celular no sube fotos.
Si un servicio lo usas a diario, activa su autoarranque: espera a que el disco esté montado y lo enciende
(`systemctl --user enable immich-autoarranque`; el Panel lo marca *arranca con la PC*).

```bash
systemctl --user status nas-panel immich-server              # estado
systemctl --user start  nas-samba                              # lo mismo que el botón del Panel
podman ps
python3 -m unittest discover -s tests -v                       # pruebas del Panel
```

### Mudarlo a otra máquina

Los **archivos** viven en el disco de datos; el **sistema** vive en `~/nas` (unos MB). Copia `~/nas`
(con su `.env` y `appdata/`), conecta el disco, repunta `~/nas/datos` y corre `./instalar.sh`.

### Fotos organizadas por fecha (opcional)

`bin/organizar-por-fecha.sh` arma cada hora (timer `organizar-fotos.timer`) una vista
`datos/fotos-por-fecha/<persona>/<AÑO>/<AÑO-MM-DD>/{fotos,videos}/` con **enlaces duros** sacados de la
base de Immich: encuentras tus fotos sin Immich y no ocupa espacio extra. **No es respaldo** (son los
mismos bytes).

## Seguridad

- El Panel pide usuario y clave (Basic auth) en todas sus páginas; `/salud` y `/salud/vm` responden sin
  login y no revelan nada. Las acciones exigen el encabezado `X-Panel` (protege contra CSRF) y quedan en
  la bitácora (`appdata/panel/bitacora.jsonl`).
- Solo Nextcloud (si lo activas) se ve desde internet, por Tailscale Funnel, con verificación en dos pasos
  obligatoria.
- En la LAN el Panel va por HTTP en claro; desde fuera, solo por `tailscale serve` (HTTPS). **Nunca abras
  puertos en el módem.**
- Un solo disco **no es respaldo**: falta una segunda copia.

## Contribuir

Lee [AGENTS.md](AGENTS.md) (las reglas del repo). El pre-commit `scripts/verificar-sin-datos-personales.sh`
impide que tus IPs, nombres o claves lleguen a git: instálalo con
`scripts/verificar-sin-datos-personales.sh --instalar`.

Licencia: [MIT](LICENSE).
