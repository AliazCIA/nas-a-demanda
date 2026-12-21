#!/usr/bin/env python3
"""Panel del NAS: el Tablero (inicio), encender/apagar a demanda cada servicio y la VM, bitácora y guía.

Arranca con la PC; los servicios NO arrancan solos salvo que actives su autoarranque — ver DECISIONES.md.
Solo librería estándar. Direcciones y claves salen de ~/nas/.env (ver .env.example); lo de tu casa
(discos, personas, acceso de cada servicio) de panel/config.json (ver config.example.json).
Pruebas: python3 -m unittest discover -s tests -v
"""
import base64
import hmac
import json
import os
import shutil
import socket
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HOME = Path.home()
NAS = Path(os.environ.get("NAS_DIR", HOME / "nas"))
AQUI = Path(__file__).parent
VIRSH = ["virsh", "-c", "qemu:///system"]


def cargar_env():
    env = {}
    archivo = NAS / ".env"
    if archivo.exists():
        for linea in archivo.read_text().splitlines():
            if "=" in linea and not linea.lstrip().startswith("#"):
                k, v = linea.split("=", 1)
                env[k.strip()] = v.strip()
    return env


def cargar_config():
    """config.json es de tu casa (no va a git); sin él se usa el ejemplo versionado."""
    propio = Path(os.environ.get("PANEL_CONFIG", AQUI / "config.json"))
    return json.loads((propio if propio.exists() else AQUI / "config.example.json").read_text())


CONF = cargar_env()
CASA = cargar_config()
PUERTO = int(CONF.get("PANEL_PUERTO", "3001"))
PUERTOS_EXTRA = [int(p) for p in CONF.get("PANEL_PUERTOS_EXTRA", "3000").split(",") if p.strip()]
BITACORA = Path(os.environ.get("PANEL_BITACORA", NAS / "appdata/panel/bitacora.jsonl"))
NAS_IP = CONF.get("NAS_IP", "<ip-del-nas>")
DISCO = CONF.get("DISCO_NOMBRE", "de datos")
VM = CONF.get("VM_NOMBRE", "")
VM_RDP = (CONF.get("VM_IP", ""), 3389)
NEXTCLOUD_URL = CONF.get("NEXTCLOUD_URL", "")

# Lo que las páginas necesitan para armar direcciones (así no llevan IPs escritas).
RED = {"titulo": CONF.get("NAS_TITULO", "Mi NAS"), "nas_ip": NAS_IP,
       "tailscale_ip": CONF.get("NAS_TAILSCALE_IP", ""), "tailscale_dns": CONF.get("NAS_TAILSCALE_DNS", ""),
       "nextcloud_url": NEXTCLOUD_URL, "vm": bool(VM), "panel_puerto": PUERTO}

# Discos que el Panel vigila. "ruta": un punto de montaje o una carpeta dentro del disco (p. ej. ~/nas/datos).
DISCOS = {clave: {"nombre": d.get("nombre") or (DISCO if clave == "datos" else clave),
                  "detalle": d.get("detalle", ""), "ruta": os.path.expanduser(d["ruta"])}
          for clave, d in CASA.get("discos", {}).items()}

# Acceso: "casa" = solo en tu red; "tailscale" = fuera con Tailscale prendido; "internet" = fuera sin VPN.
# auto = unidad que lo enciende al arrancar la PC (si está habilitada, "arranca con la PC").
# Orden de units = orden de arranque; se apagan al revés. discos = sin ellos no se enciende.
GRUPOS = {
    "immich": {"nombre": "Fotos", "app": "Immich", "para": "Fotos y videos de cada persona; el cel las sube solo",
               "acceso": ["casa", "tailscale"], "discos": ["datos"], "url": ":2283",
               "auto": "immich-autoarranque.service",
               "units": ["immich-postgres", "immich-redis", "immich-ml", "immich-server"]},
}
if NEXTCLOUD_URL:  # opcional: solo si .env define NEXTCLOUD_URL (ver docs/nextcloud.md)
    GRUPOS["nextcloud"] = {"nombre": "Archivos tipo Dropbox", "app": "Nextcloud",
                           "para": "Tus carpetas desde la app de Nextcloud, en casa o fuera",
                           "acceso": ["casa", "tailscale", "internet"], "discos": ["datos"],
                           "url": NEXTCLOUD_URL, "auto": "nextcloud.service",
                           "units": ["nextcloud-db", "nextcloud-redis", "nextcloud"]}
GRUPOS.update({
    "samba": {"nombre": "Carpetas de red", "app": "Samba", "para": f"\\\\{NAS_IP} en Windows, la VM y el cel",
              "acceso": ["casa", "tailscale"], "discos": ["datos"], "url": None,
              "auto": "samba-autoarranque.service", "units": ["nas-samba"]},
    "syncthing": {"nombre": "Respaldo continuo", "app": "Syncthing", "para": "Copia automática de carpetas de cels y laptops",
                  "acceso": ["casa", "tailscale"], "discos": ["datos"], "url": ":8384", "auto": None,
                  "units": ["nas-syncthing"]},
    "archivos": {"nombre": "Explorador web", "app": "FileBrowser", "para": "Ver y mover archivos del NAS desde el navegador",
                 "acceso": ["casa", "tailscale"], "discos": ["datos"], "url": ":8081", "auto": None,
                 "units": ["nas-archivos"]},
})
if VM:  # la VM y su portal web solo existen si .env define VM_NOMBRE
    GRUPOS["vm"] = {"nombre": "Windows", "app": "máquina virtual", "para": f"Escritorio por la app Windows App a {NAS_IP}",
                    "acceso": ["casa", "tailscale"], "discos": [], "url": None, "auto": None, "units": []}
    GRUPOS["guacamole"] = {"nombre": "Windows en el navegador", "app": "Guacamole",
                           "para": "El escritorio sin app (necesita la VM prendida)",
                           "acceso": ["casa", "tailscale"], "discos": [], "url": ":8080/guacamole", "auto": None,
                           "units": ["nas-guacd", "nas-guacamole"]}

# config.json puede ajustar, por servicio, desde dónde se entra, qué discos usa y su descripción.
for _clave, _cambios in CASA.get("servicios", {}).items():
    if _clave in GRUPOS:
        GRUPOS[_clave].update({k: v for k, v in _cambios.items() if k in ("acceso", "discos", "para")})

# Qué ve cada persona en el inicio: (servicio, nota). Un servicio que no existe en esta casa se omite.
PERSONAS = {clave: {"nombre": p["nombre"],
                    "apps": [(a["servicio"], a.get("nota", "")) for a in p.get("apps", []) if a["servicio"] in GRUPOS]}
            for clave, p in CASA.get("personas", {}).items()}


def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=30)


def montado(ruta):
    """Montado = la ruta está en OTRO sistema de archivos que el del sistema (o es la raíz).

    Una carpeta vacía con el mismo nombre en el disco del sistema NO cuenta: un servicio arrancado
    sin su disco escribiría en el disco del sistema (o fallaría en silencio).
    """
    if ruta == "/":
        return True
    real = Path(ruta).resolve()
    try:
        if not real.is_dir():
            return False
        return os.path.ismount(real) or os.stat(real).st_dev not in (os.stat(HOME).st_dev, os.stat("/").st_dev)
    except OSError:
        return False


def estado_discos():
    out = []
    for clave, d in DISCOS.items():
        m = montado(d["ruta"])
        item = {"clave": clave, "nombre": d["nombre"], "detalle": d["detalle"], "ruta": d["ruta"], "montado": m}
        if m:
            try:
                u = shutil.disk_usage(Path(d["ruta"]).resolve())
                item.update(total_gb=round(u.total / 1e9), libre_gb=round(u.free / 1e9))
            except OSError:  # se desconectó entre una revisión y otra: se ve sin espacio, no truena
                pass
        out.append(item)
    return out


def estado_units(units):
    activos = [run(["systemctl", "--user", "is-active", u]).stdout.strip() for u in units]
    if all(a == "active" for a in activos):
        return "encendido"
    if any(a in ("activating", "deactivating", "reloading") for a in activos):
        return "cambiando"
    if any(a == "active" for a in activos):
        return "a medias"
    if any(a == "failed" for a in activos):
        return "falló"
    return "apagado"


def estado_vm():
    s = run(VIRSH + ["domstate", VM]).stdout.strip()
    return {"ejecutando": "encendido", "apagado": "apagado", "running": "encendido",
            "shut off": "apagado"}.get(s, s or "desconocido")


def vm_lista_para_rdp():
    """Encendida no basta: Windows tarda en arrancar; solo cuenta si su RDP ya acepta conexiones."""
    if not VM or estado_vm() != "encendido":
        return False
    try:
        with socket.create_connection(VM_RDP, timeout=2):
            return True
    except OSError:
        return False


def arranque_automatico():
    """Units que default.target arranca al encender la PC (la fuente real, no una lista escrita a mano)."""
    return set(run(["systemctl", "--user", "show", "default.target", "-p", "Wants", "--value"]).stdout.split())


def discos_faltantes(g):
    """Un disco que config.json no define cuenta como faltante: ante la duda, no se enciende."""
    return [DISCOS[d]["nombre"] if d in DISCOS else d for d in g["discos"]
            if d not in DISCOS or not montado(DISCOS[d]["ruta"])]


def estado_pc():
    """Uso de la PC: carga del procesador (promedio 1 min, en % de los núcleos) y memoria."""
    carga = float(Path("/proc/loadavg").read_text().split()[0])
    mem = dict(l.split(":", 1) for l in Path("/proc/meminfo").read_text().splitlines() if ":" in l)
    kb = lambda k: int(mem[k].split()[0])
    return {"cpu_pct": min(100, round(carga * 100 / (os.cpu_count() or 1))),
            "ram_total_gb": round(kb("MemTotal") / 1e6, 1), "ram_libre_gb": round(kb("MemAvailable") / 1e6, 1)}


def estado_docker():
    """Contenedores de Docker, si hay (otros proyectos de la PC). Solo lectura: se manejan en Portainer."""
    try:
        r = run(["docker", "ps", "-a", "--format", "{{.Names}}\t{{.State}}"])
    except (OSError, subprocess.SubprocessError):
        return []
    if r.returncode != 0:
        return []
    return [{"nombre": n, "corriendo": e == "running"}
            for n, _, e in (l.partition("\t") for l in r.stdout.splitlines() if l.strip())]


def estado():
    auto = arranque_automatico()
    grupos = []
    for clave, g in GRUPOS.items():
        est = estado_vm() if clave == "vm" else estado_units(g["units"])
        grupos.append({"clave": clave, "nombre": g["nombre"], "app": g["app"], "para": g["para"], "estado": est,
                       "url": g["url"], "acceso": g["acceso"],
                       "con_la_pc": bool(g["auto"]) and g["auto"] in auto,
                       "discos": [DISCOS[d]["nombre"] if d in DISCOS else d for d in g["discos"]],
                       "faltan_discos": discos_faltantes(g)})
    personas = [{"clave": k, "nombre": p["nombre"],
                 "apps": [{"servicio": c, "nota": n} for c, n in p["apps"]]} for k, p in PERSONAS.items()]
    return {"red": RED, "discos": estado_discos(), "grupos": grupos, "personas": personas,
            "pc": estado_pc(), "docker": estado_docker()}


def anotar(usuario, ip, clave, que, code, detalle=""):
    BITACORA.parent.mkdir(parents=True, exist_ok=True)
    g = GRUPOS.get(clave)
    with BITACORA.open("a") as f:
        f.write(json.dumps({"fecha": time.strftime("%Y-%m-%d %H:%M:%S"), "usuario": usuario, "ip": ip,
                            "servicio": f'{g["nombre"]} ({g["app"]})' if g else clave, "accion": que,
                            "resultado": "hecho" if code == 200 else f"rechazado ({detalle})"},
                           ensure_ascii=False) + "\n")


def leer_bitacora(n=15):
    if not BITACORA.exists():
        return []
    lineas = BITACORA.read_text().splitlines()[-n:]
    return [json.loads(l) for l in reversed(lineas) if l.strip()]


def accion(clave, que):
    g = GRUPOS.get(clave)
    if g is None or que not in ("encender", "apagar"):
        return 404, {"error": "No existe ese servicio o acción."}
    if que == "encender":
        faltan = discos_faltantes(g)
        if faltan:
            return 409, {"error": f"Falta el disco {', '.join(faltan)}: conéctalo y vuelve a intentar."}
    if clave == "vm":
        r = run(VIRSH + (["start", VM] if que == "encender" else ["shutdown", VM]))
    elif que == "encender":
        run(["systemctl", "--user", "reset-failed", *g["units"]])
        r = run(["systemctl", "--user", "start", "--no-block", *g["units"]])
    else:
        r = run(["systemctl", "--user", "stop", "--no-block", *reversed(g["units"])])
    if r.returncode != 0:
        return 500, {"error": (r.stderr or r.stdout).strip()}
    return 200, {"ok": True}


# "/" es el inicio (el Tablero); "/inicio" queda por compatibilidad con enlaces viejos.
ARCHIVOS = {"/": "inicio.html", "/inicio": "inicio.html", "/servicios": "index.html", "/ayuda": "ayuda.html"}


class Handler(BaseHTTPRequestHandler):
    usuario = ""

    def autorizado(self):
        h = self.headers.get("Authorization", "")
        if not h.startswith("Basic "):
            return False
        try:
            user, _, pw = base64.b64decode(h[6:]).decode().partition(":")
        except Exception:
            return False
        env = cargar_env()  # se relee: cambiar la clave en .env no exige reiniciar el Panel
        ok = (hmac.compare_digest(user, env.get("PANEL_USUARIO", "")) and
              hmac.compare_digest(pw, env.get("PANEL_PASSWORD", "")) and pw != "")
        if ok:
            self.usuario = user
        return ok

    def ip(self):
        # Por Tailscale Serve llega desde 127.0.0.1; el cliente real viene en X-Forwarded-For.
        return (self.headers.get("X-Forwarded-For") or self.client_address[0]).split(",")[0].strip()

    def responder(self, code, cuerpo, tipo="application/json"):
        data = cuerpo if isinstance(cuerpo, bytes) else json.dumps(cuerpo, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", tipo)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def exigir_login(self):
        if self.autorizado():
            return True
        self.send_response(401)
        self.send_header("WWW-Authenticate", 'Basic realm="Panel del NAS", charset="UTF-8"')
        self.send_header("Content-Length", "0")
        self.end_headers()
        return False

    def do_GET(self):
        if self.path == "/salud":  # sin login: solo para monitores externos, no revela nada
            self.responder(200, b"ok", "text/plain")
            return
        if self.path == "/salud/vm":  # sin login: 200 = la VM acepta RDP, 503 = no
            lista = vm_lista_para_rdp()
            self.responder(200 if lista else 503, b"lista" if lista else b"no disponible", "text/plain")
            return
        if not self.exigir_login():
            return
        ruta = self.path.split("?")[0].split("#")[0]
        if ruta in ARCHIVOS:
            self.responder(200, (AQUI / ARCHIVOS[ruta]).read_bytes(), "text/html; charset=utf-8")
        elif ruta == "/api/estado":
            self.responder(200, estado())
        elif ruta == "/api/bitacora":
            self.responder(200, leer_bitacora())
        else:
            self.responder(404, {"error": "no existe"})

    def do_POST(self):
        if not self.exigir_login():
            return
        # Un formulario de otro sitio no puede mandar este encabezado (CSRF).
        if self.headers.get("X-Panel") != "1":
            self.responder(403, {"error": "falta X-Panel"})
            return
        partes = self.path.strip("/").split("/")
        if len(partes) != 3 or partes[0] != "api":
            self.responder(404, {"error": "no existe"})
            return
        code, cuerpo = accion(partes[1], partes[2])
        if code != 404:
            anotar(self.usuario, self.ip(), partes[1], partes[2], code, cuerpo.get("error", ""))
        self.responder(code, cuerpo)

    def log_message(self, fmt, *args):
        pass


if __name__ == "__main__":
    # El mismo Panel escucha también en PANEL_PUERTOS_EXTRA (3000 = donde vivía el Tablero de Homepage).
    for p in PUERTOS_EXTRA:
        try:
            threading.Thread(target=ThreadingHTTPServer(("0.0.0.0", p), Handler).serve_forever, daemon=True).start()
        except OSError as e:  # puerto ocupado (p. ej. un Tablero viejo aún prendido): sigue en el principal
            print(f"Panel: no pude escuchar en {p}: {e}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", PUERTO), Handler).serve_forever()
