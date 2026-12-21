# El Tablero

El Tablero es la página de entrada del NAS: `http://<NAS_IP>:3001` (también responde en `:3000`, donde
vivía el Tablero viejo de Homepage). Lo sirve el mismo Panel (`panel/panel.py`), así que pide el mismo
usuario y clave (`PANEL_USUARIO` / `PANEL_PASSWORD` de `.env`).

| Página | Dirección | Qué tiene |
|---|---|---|
| Tablero | `/` (y `/inicio`) | Pestañas por persona · desde dónde funciona cada cosa · administrar la PC · discos y uso de la PC · Docker |
| Encender y apagar | `/servicios` | Cada servicio con su estado, *Encender / Apagar* con confirmación y los últimos cambios |
| Guía | `/ayuda` | Qué es cada cosa, cómo se usa, agregar a alguien, cambiar cosas, seguridad |

## Qué hay en el Tablero

- **¿De quién?** Una pestaña por persona. Cada servicio sale como tarjeta con su app (Immich, Nextcloud,
  Samba…), una nota corta (qué cuenta usa), si está prendido, si arranca con la PC, desde dónde funciona y
  un botón: *Abrir* si está prendido, *Encender* si no (desactivado si falta su disco).
- **¿Desde dónde funciona cada cosa?** Tres columnas: 🏠 solo en casa · 🔒 fuera con Tailscale ·
  🌐 desde cualquier lugar. Al tocar un servicio se abre, se enciende o (Samba, la VM) dice cómo entrar.
- **Administrar la PC:** encender y apagar, Cockpit (`:9090`), FileBrowser, Tailscale, la guía y Portainer
  (`:9443`) si la PC tiene Docker.
- **Discos y esta PC:** espacio libre de cada disco, "No conectado" si falta, y procesador y memoria.
- **Docker:** solo si la PC tiene contenedores de Docker (de otros proyectos); solo lectura.
- Cada sección se pliega tocando su título; el navegador recuerda cuáles cerraste y qué persona elegiste.
- El letrero de arriba resume: falta un disco, algo que debería arrancar con la PC está apagado, o "Todo lo
  de siempre está funcionando".

Las direcciones salen de `.env` (`NAS_IP`, `NAS_TAILSCALE_IP`, `NAS_TAILSCALE_DNS`, `NEXTCLOUD_URL`,
`NAS_TITULO`) por `/api/estado`: las páginas no llevan IPs escritas. Abierto por el nombre de Tailscale
(`*.ts.net`), los servicios se abren por la IP de Tailscale.

## Tu casa: `panel/config.json`

Lo que es de cada casa vive en `~/nas/panel/config.json` (no va a git; `instalar.sh` lo crea una vez desde
`panel/config.example.json`). Después de editarlo: `systemctl --user restart nas-panel`.

```json
{
  "discos": {
    "sistema": {"nombre": "Sistema", "detalle": "El disco de la PC", "ruta": "/"},
    "datos":   {"nombre": "Datos", "detalle": "Disco externo: fotos y carpetas", "ruta": "~/nas/datos"},
    "juegos":  {"nombre": "Juegos", "detalle": "Disco interno", "ruta": "/mnt/juegos"}
  },
  "servicios": {
    "syncthing": {"acceso": ["casa"]},
    "nextcloud": {"discos": ["datos", "juegos"]}
  },
  "personas": {
    "ana":  {"nombre": "Ana",  "apps": [{"servicio": "immich", "nota": "Con tu cuenta"},
                                        {"servicio": "samba",  "nota": "Usuario ana"}]},
    "luis": {"nombre": "Luis", "apps": []}
  }
}
```

- **`discos`**: los que el Panel vigila. `ruta` es un punto de montaje o una carpeta dentro del disco. Cuenta
  como conectado solo si está en **otro** sistema de archivos que el del sistema: una carpeta vacía con el
  mismo nombre no cuenta. El disco `datos` es el que usan por defecto Immich, Nextcloud, Samba, Syncthing y
  FileBrowser; si no le pones `nombre`, se usa `DISCO_NOMBRE` de `.env`.
- **`servicios`** (opcional): por servicio puedes cambiar `acceso` (`casa`, `tailscale`, `internet`),
  `discos` (sin ellos no enciende; un disco que no esté en `discos` cuenta como faltante) y `para` (la
  descripción). Nada más: qué se arranca y en qué orden vive en el código (`GRUPOS` de `panel/panel.py`).
- **`personas`**: quién aparece en las pestañas y qué ve. Servicios válidos: `immich`, `nextcloud`, `samba`,
  `syncthing`, `archivos`, `vm`, `guacamole`. Uno que tu casa no tenga (Nextcloud sin `NEXTCLOUD_URL`, la VM
  sin `VM_NOMBRE`) simplemente no se muestra. Una persona sin servicios sale con un botón a la guía
  "Agregar a alguien".

## "Arranca con la PC"

La etiqueta sale de systemd (`systemctl --user show default.target -p Wants`), no de una lista escrita:

```bash
systemctl --user enable immich-autoarranque    # Immich arranca solo (espera al disco)
systemctl --user enable samba-autoarranque     # Samba arranca solo (espera al disco)
systemctl --user disable immich-autoarranque   # vuelve a "se prende a mano"
```

Nextcloud se activa descomentando `[Install]` en `stack/nextcloud.container` (ver [nextcloud.md](nextcloud.md)).

## Cambiar las páginas

Son HTML simples en `~/nas/panel/` (`inicio.html`, `index.html`, `ayuda.html`), sin compilar nada: edita y
recarga. Un servicio nuevo se agrega en `GRUPOS` de `panel/panel.py` (AGENTS.md §2) y su ícono en `ICONO`
de `inicio.html`. Antes de cerrar un cambio: `python3 -m unittest discover -s tests -v`.

## Si algo sale mal

- **Pide usuario y clave otra vez:** son `PANEL_USUARIO` / `PANEL_PASSWORD` de `~/nas/.env` (`~/nas/bin/claves.sh`).
- **No abre en `:3000`:** algo más ocupa ese puerto (p. ej. el Tablero viejo):
  `systemctl --user stop nas-tablero` y `systemctl --user restart nas-panel`. Sin el 3000, el Panel sigue en el `:3001`.
- **Un disco sale "No conectado" estando conectado:** revisa su `ruta` en `config.json` y que
  `~/nas/datos` apunte a la carpeta del disco.
- **No ves una persona o un servicio:** revisa `config.json` (un JSON con una coma de más no carga:
  `python3 -m json.tool ~/nas/panel/config.json`) y reinicia el Panel.
