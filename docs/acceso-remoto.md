# Acceso desde fuera de casa (Tailscale)

**Regla: nunca abras puertos en el módem.** Todo lo de fuera va por [Tailscale](https://tailscale.com),
una red privada entre tus propios aparatos.

## Montarlo

1. Instala Tailscale en la PC y entra con tu cuenta: `sudo tailscale up`. Anota su IP (`tailscale ip -4`) en
   `NAS_TAILSCALE_IP` y su nombre MagicDNS en `NAS_TAILSCALE_DNS` (`.env`): el Tablero las usa para armar
   las direcciones de fuera.
2. Instala Tailscale en el celular con la misma cuenta.
3. **Panel con HTTPS** (certificado real, solo visible dentro de tu red Tailscale):
   ```bash
   sudo tailscale serve --bg --https=443 http://127.0.0.1:3001   # persiste al reiniciar
   sudo tailscale serve --https=443 off                          # para quitarlo
   ```
   Desde fuera abre `https://<NAS_TAILSCALE_DNS>`: es el Tablero, y sus botones abren cada servicio por la
   IP de Tailscale.
4. Immich y los demás desde fuera: `http://<NAS_TAILSCALE_IP>:2283`, `:8384`…

## Sin VPN: solo Nextcloud (opcional)

Para quien no quiere prender Tailscale en el aparato, **Nextcloud** (archivos tipo Dropbox) puede verse
desde internet por **Tailscale Funnel**: HTTPS con certificado real, sin abrir puertos en el módem.

```bash
sudo tailscale funnel --bg --https=8443 http://127.0.0.1:8095   # Nextcloud en https://<NAS_TAILSCALE_DNS>:8443
sudo tailscale funnel --https=8443 off                          # para quitarlo
```

Es lo **único** que se publica así: el Panel, Immich, Samba y la VM siguen solo en casa o por Tailscale.
Antes de publicarlo, activa la verificación en dos pasos obligatoria: [nextcloud.md](nextcloud.md).

## Endurecerlo

- **Tailnet Lock** (`tailscale lock init`): solo entran equipos firmados por uno de confianza. Guarda los
  códigos de desactivación de emergencia **fuera** de la PC (papel o gestor de contraseñas).
- Equipo nuevo con Tailnet Lock: entra bloqueado; en la consola → Máquinas copia el
  `tailscale lock sign nodekey:... tlpub:...` y córrelo en la PC.
- Otra persona: consola → Usuarios → Invitar usuario (con su propia cuenta).
- En la PC Tailscale queda **siempre** prendido; el túnel se prende y apaga en el celular.

## Immich en el celular

En la app de Immich: dirección local `http://<NAS_IP>:2283` (en la WiFi de casa) y externa
`http://<NAS_TAILSCALE_IP>:2283`.
