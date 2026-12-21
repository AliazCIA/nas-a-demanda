# Nextcloud (opcional): archivos tipo Dropbox, desde fuera sin VPN

Nextcloud da una app (Android, iPhone, escritorio) para ver y sincronizar tus carpetas **en casa o fuera,
sin prender Tailscale en el aparato**. Es lo único del NAS que se publica a internet, y solo por
**Tailscale Funnel** (HTTPS con certificado real, sin abrir puertos en el módem). Todo lo demás sigue solo
en casa o por Tailscale ([acceso-remoto.md](acceso-remoto.md)).

Si `NEXTCLOUD_URL` está vacío en `.env`, el Panel no lo muestra y nada de esto corre.

## Piezas

| Archivo | Qué es |
|---|---|
| `stack/nextcloud.container` | Nextcloud (Apache). Solo escucha en `127.0.0.1:8095` |
| `stack/nextcloud-db.container` | PostgreSQL, en `appdata/nextcloud/db` (disco del sistema; **nunca** NTFS) |
| `stack/nextcloud-redis.container` | Caché (valkey) |
| `systemd/nextcloud-cron.{service,timer}` | Tareas de fondo (`cron.php`) cada 5 min, solo si Nextcloud está prendido |

Carpetas: la app en `appdata/nextcloud/html`; los archivos propios de cada usuario en
`~/nas/datos/nextcloud-datos` (necesita un sistema de archivos **Linux**: ext4/btrfs; si tu disco de datos
es NTFS/exFAT, cambia ese `Volume=` a otro disco). Las carpetas de red se montan en `/externos/…`.

## Instalación

1. En `.env`: `NEXTCLOUD_URL=https://<NAS_TAILSCALE_DNS>:8443` y cambia las claves `NC_DB_PASSWORD` y
   `NC_ADMIN_PASSWORD` (y si quieres `NC_DB_USER` / `NC_ADMIN_USER`). `NAS_TAILSCALE_DNS` también debe estar
   lleno: es el dominio de confianza de Nextcloud.
2. Crea su carpeta de datos: `mkdir -p ~/nas/datos/nextcloud-datos`.
3. `./instalar.sh` (enlaza los quadlets y crea `appdata/nextcloud/`) y reinicia el Panel:
   `systemctl --user restart nas-panel`. Ya sale en el Tablero.
4. Enciéndelo desde el Panel (la primera vez tarda unos minutos: instala la base de datos).
5. Tareas de fondo: `systemctl --user enable --now nextcloud-cron.timer` y
   `podman exec -u www-data nextcloud php occ background:cron`.
6. Publícalo (persiste al reiniciar):
   ```bash
   sudo tailscale funnel --bg --https=8443 http://127.0.0.1:8095
   sudo tailscale funnel --https=8443 off       # para quitarlo de internet
   ```

En los comandos de abajo, `occ` es `podman exec -u www-data nextcloud php occ`.

## Seguridad (antes de publicarlo)

- **Verificación en dos pasos obligatoria para todos:**
  ```bash
  occ app:enable twofactor_totp
  occ twofactorauth:enforce --on
  ```
  Cada quien la configura al entrar la primera vez (Google Authenticator, Aegis…).
- **IP real del cliente** (para que el freno de fuerza bruta cuente bien): Funnel entra por la red de
  podman, así que hay que confiar en ella como proxy. Ve su rango con
  `podman network inspect nas --format '{{range .Subnets}}{{.Subnet}}{{end}}'` y:
  ```bash
  occ config:system:set trusted_proxies 0 --value=<rango-de-la-red-nas>
  occ config:system:set forwarded_for_headers 0 --value=HTTP_X_FORWARDED_FOR
  ```
  Comprueba: entra con una clave mala desde el cel con datos y revisa en *Registro* que sale la IP pública
  del cel, no la de la red de podman.

## Carpetas de red dentro de Nextcloud

1. Agrega la carpeta al quadlet (una línea por carpeta) y reinicia:
   `Volume=%h/nas/datos/archivos:/externos/archivos`.
2. `occ app:enable files_external`.
3. Como administrador: tu foto → *Configuración de administración* → *Almacenamiento externo* → *Local*,
   ruta `/externos/archivos`, y en *Disponible para* los usuarios que la puedan ver.

## Usuarios

Tu foto → *Cuentas* → *Nueva cuenta*. En la app del cel: dirección `NEXTCLOUD_URL`, su usuario y clave, y
el código de 6 dígitos. Para que salga en su pestaña del Tablero, agrégale
`{"servicio": "nextcloud", "nota": "Usuario …"}` en `panel/config.json` ([tablero.md](tablero.md)).

## Que arranque con la PC

Por defecto es a demanda. Para que arranque solo, quita los `#` de `[Install]` al final de
`stack/nextcloud.container` y corre `systemctl --user daemon-reload`. El Panel lo marca *arranca con la PC*.
(Nota: no espera al disco de datos como los `*-autoarranque`; úsalo si el disco está montado desde el arranque,
p. ej. en `/etc/fstab`.)

## Gotchas

- **`UserNS=keep-id:uid=33,gid=33` + `User=0:0` van juntos.** `keep-id` hace que `www-data` (33) del
  contenedor sea tu usuario en el host (así puede escribir en las carpetas de red); sin `User=0:0` el
  arranque de la imagen corre como `www-data` y truena con `cannot create redis-session.ini`.
- **`${VAR}` en `PodmanArgs=` necesita `EnvironmentFile=` en `[Service]`.** El `EnvironmentFile=` de
  `[Container]` solo se convierte en `--env-file` para podman; quien sustituye `${NC_DB_PASSWORD}` en la línea
  de comando es systemd, y solo ve las variables del `[Service]`. Por eso el contenedor **no** recibe el
  `.env` completo: solo las variables que se le pasan una por una.
- Si cambias `NAS_TAILSCALE_DNS` después de instalar, actualiza también `trusted_domains` y `overwritehost`
  dentro de Nextcloud (`occ config:system:get trusted_domains`): la imagen solo los escribe la primera vez.
