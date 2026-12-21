#!/usr/bin/env bash
# Instala/actualiza el NAS en ESTA máquina. Idempotente: se puede correr las veces que sea.
# El repo debe vivir en ~/nas (los quadlets usan %h/nas). Requisitos y pasos: README.md.
set -euo pipefail
N="$(cd "$(dirname "$0")" && pwd)"
[[ "$N" == "$HOME/nas" ]] || { echo "✖ Clona el repo en ~/nas (está en $N)." >&2; exit 1; }
for c in podman systemctl python3; do
    command -v "$c" >/dev/null || { echo "✖ Falta $c." >&2; exit 1; }
done

# 1) Secretos: se crean desde los ejemplos y se detiene para que los llenes.
falta=0
for f in .env; do
    if [[ ! -f "$N/$f" ]]; then
        cp "$N/$f.example" "$N/$f"; chmod 600 "$N/$f"
        echo "→ Creé $f desde $f.example: llénalo."; falta=1
    fi
done
if [[ ! -e "$N/appdata/samba/samba.env" ]]; then
    mkdir -p "$N/appdata/samba"
    cp "$N/plantillas/samba/samba.env.example" "$N/appdata/samba/samba.env"; chmod 600 "$N/appdata/samba/samba.env"
    echo "→ Creé appdata/samba/samba.env: pon tu usuario y clave de Samba."; falta=1
fi
[[ $falta -eq 0 ]] || { echo "Vuelve a correr ./instalar.sh cuando termines de editarlos."; exit 0; }

# 2) Disco de datos: ~/nas/datos debe apuntar a la carpeta del disco externo.
if [[ ! -L "$N/datos" ]]; then
    echo "⚠ Falta el enlace al disco: ln -sfn /ruta/al/disco/NAS ~/nas/datos (los servicios que lo usan no encenderán sin él)."
fi

# 3) appdata: configuración y bases de datos, SIEMPRE en el disco del sistema (Linux), nunca en el externo.
mkdir -p "$N"/appdata/{panel,filebrowser,immich/postgres,syncthing,guacamole,nextcloud/html,nextcloud/db}
[[ -f "$N/appdata/filebrowser/config.yaml" ]] || cp "$N/plantillas/filebrowser/config.yaml" "$N/appdata/filebrowser/"

# Lo de tu casa (discos, personas, qué ve cada una) para el Tablero: se copia UNA vez; después es tuyo.
if [[ ! -f "$N/panel/config.json" ]]; then
    cp "$N/panel/config.example.json" "$N/panel/config.json"
    echo "→ Creé panel/config.json: pon tus discos y tus personas (guía: docs/tablero.md)."
fi

python3 - "$N" <<'EOF'
import sys
from pathlib import Path
n = Path(sys.argv[1])
env = dict(l.split("=", 1) for l in (n / ".env").read_text().splitlines() if "=" in l and not l.startswith("#"))
vm = env.get("VM_NOMBRE", "").strip()
g = n / "appdata/guacamole/user-mapping.xml"
if vm and not g.exists():
    g.write_text((n / "plantillas/guacamole/user-mapping.xml.example").read_text())
    g.chmod(0o600)
    print("→ Creé appdata/guacamole/user-mapping.xml: pon tu usuario, clave (MD5) y la IP de la VM.")
EOF

# 4) Enlaza los quadlets y servicios de usuario (editar el repo = editar el sistema).
D="$HOME/.config/containers/systemd"; U="$HOME/.config/systemd/user"
mkdir -p "$D" "$U"
# Enlaces a archivos que el repo ya no trae (p. ej. el Tablero de Homepage, retirado): se apagan y se quitan.
# El Tablero viejo ocupaba el 3000, donde ahora también responde el Panel.
systemctl --user stop nas-tablero.service 2>/dev/null || true
for l in "$D"/* "$U"/*; do
    [[ -L "$l" && ! -e "$l" && "$(readlink "$l")" == "$N"/* ]] && { echo "→ Quité el enlace viejo $(basename "$l")"; rm "$l"; }
done
for f in "$N"/stack/*; do ln -sfn "$f" "$D/$(basename "$f")"; done
for f in "$N"/systemd/*; do ln -sfn "$f" "$U/$(basename "$f")"; done

loginctl enable-linger "$USER" 2>/dev/null || true
systemctl --user daemon-reload
# Con la PC solo arranca el Panel (que ES el Tablero); lo demás se enciende desde él.
systemctl --user enable nas-panel.service organizar-fotos.timer
systemctl --user restart nas-panel.service
systemctl --user start organizar-fotos.timer
IP="$(grep -m1 '^NAS_IP=' "$N/.env" | cut -d= -f2-)"
echo "✔ Listo. Tablero: http://$IP:3001 (también en :3000) · claves: ~/nas/bin/claves.sh"
