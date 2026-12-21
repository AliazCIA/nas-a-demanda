"""Pruebas del Panel: cada regla en las dos direcciones (deja lo que debe y niega lo que no).

Corre con: python3 -m unittest discover -s tests -v   (no toca servicios reales: systemctl va simulado)
"""
import base64
import importlib
import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.request
from pathlib import Path
from types import SimpleNamespace
from urllib.error import HTTPError

RAIZ = Path(__file__).resolve().parent.parent
USUARIO, CLAVE = "admin", "secreta"
ENV = f"PANEL_USUARIO={USUARIO}\nPANEL_PASSWORD={CLAVE}\nNAS_IP=192.0.2.10\nDISCO_NOMBRE=PRUEBA\nVM_NOMBRE=\n"
CONFIG = {
    "discos": {"sistema": {"nombre": "Sistema", "ruta": "/"},
               "datos": {"ruta": "/prueba/datos"},
               "extra": {"nombre": "Extra", "ruta": "/prueba/extra"}},
    "personas": {"ana": {"nombre": "Ana", "apps": [{"servicio": "immich", "nota": "Con tu cuenta"},
                                                   {"servicio": "nextcloud", "nota": "Usuario ana"},
                                                   {"servicio": "samba"}]},
                 "luis": {"nombre": "Luis", "apps": [{"servicio": "immich"}, {"servicio": "vm"},
                                                     {"servicio": "guacamole"}]},
                 "nuevo": {"nombre": "Nuevo", "apps": []}},
}


def cargar_panel(env_texto=ENV, config=CONFIG):
    """Importa panel.py contra un ~/nas falso con el .env y config.json dados (se leen al importar).

    config=None → no hay config.json y el Panel debe usar config.example.json.
    """
    tmp = Path(tempfile.mkdtemp())
    (tmp / ".env").write_text(env_texto)
    if config is not None:
        (tmp / "config.json").write_text(json.dumps(config))
    os.environ["NAS_DIR"] = str(tmp)
    os.environ["PANEL_CONFIG"] = str(tmp / "config.json")
    os.environ["PANEL_BITACORA"] = str(tmp / "bitacora.jsonl")
    sys.path.insert(0, str(RAIZ / "panel"))
    sys.modules.pop("panel", None)
    return importlib.import_module("panel")


class Falso:
    """Simula systemctl/virsh/docker: guarda los comandos y responde lo que diga la prueba."""

    def __init__(self):
        self.comandos, self.activos, self.wants = [], set(), ""

    def __call__(self, cmd):
        self.comandos.append(cmd)
        if cmd[:3] == ["systemctl", "--user", "is-active"]:
            return SimpleNamespace(returncode=0, stdout="active" if cmd[3] in self.activos else "inactive", stderr="")
        if cmd[0] == "docker":
            return SimpleNamespace(returncode=0, stdout="web-1\trunning\nviejo\texited\n", stderr="")
        if "default.target" in cmd:
            return SimpleNamespace(returncode=0, stdout=self.wants, stderr="")
        return SimpleNamespace(returncode=0, stdout="apagado", stderr="")

    def arranques(self):
        return [c for c in self.comandos if c[:3] == ["systemctl", "--user", "start"]]


class Base(unittest.TestCase):
    ENV, CONFIG = ENV, CONFIG

    def setUp(self):
        self.panel = cargar_panel(self.ENV, self.CONFIG)
        self.falso = Falso()
        self.panel.run = self.falso
        self.montados = {d["ruta"] for d in self.panel.DISCOS.values()}
        self.panel.montado = lambda ruta: ruta in self.montados
        self.srv = self.panel.ThreadingHTTPServer(("127.0.0.1", 0), self.panel.Handler)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.base = f"http://127.0.0.1:{self.srv.server_address[1]}"

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()

    def pedir(self, ruta, metodo="GET", usuario=USUARIO, clave=CLAVE, x_panel=True):
        req = urllib.request.Request(self.base + ruta, method=metodo, data=b"" if metodo == "POST" else None)
        if usuario is not None:
            req.add_header("Authorization", "Basic " + base64.b64encode(f"{usuario}:{clave}".encode()).decode())
        if x_panel:
            req.add_header("X-Panel", "1")
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, r.read()
        except HTTPError as e:
            with e:
                return e.code, e.read()

    def estado(self):
        return json.loads(self.pedir("/api/estado")[1])

    def grupos(self):
        return {g["clave"]: g for g in self.estado()["grupos"]}


class ControlDeAcceso(Base):
    def test_sin_login_no_entra_y_con_login_si(self):
        self.assertEqual(self.pedir("/api/estado", usuario=None)[0], 401)
        self.assertEqual(self.pedir("/api/estado")[0], 200)

    def test_clave_o_usuario_equivocado_no_entra(self):
        self.assertEqual(self.pedir("/api/estado", clave="mala")[0], 401)
        self.assertEqual(self.pedir("/api/estado", usuario="otro")[0], 401)
        self.assertEqual(self.pedir("/api/estado")[0], 200)

    def test_salud_responde_sin_login_y_no_revela_nada(self):
        self.assertEqual(self.pedir("/salud", usuario=None), (200, b"ok"))

    def test_sin_vm_configurada_salud_vm_es_503(self):
        self.assertEqual(self.pedir("/salud/vm", usuario=None)[0], 503)

    def test_post_sin_encabezado_del_panel_se_niega_y_con_el_si(self):
        self.assertEqual(self.pedir("/api/samba/encender", "POST", x_panel=False)[0], 403)
        self.assertEqual(self.falso.arranques(), [])
        self.assertEqual(self.pedir("/api/samba/encender", "POST")[0], 200)
        self.assertEqual(len(self.falso.arranques()), 1)

    def test_post_sin_login_no_enciende_nada(self):
        self.assertEqual(self.pedir("/api/samba/encender", "POST", usuario=None)[0], 401)
        self.assertEqual(self.falso.arranques(), [])


class ClaveVacia(unittest.TestCase):
    def test_sin_clave_configurada_nadie_entra(self):
        panel = cargar_panel("PANEL_USUARIO=admin\nPANEL_PASSWORD=\n")

        class H:
            headers = {"Authorization": "Basic " + base64.b64encode(b"admin:").decode()}

        self.assertFalse(panel.Handler.autorizado(H()))


class Discos(Base):
    def test_sin_su_disco_no_enciende_y_con_el_si(self):
        self.montados.discard("/prueba/datos")
        code, cuerpo = self.pedir("/api/samba/encender", "POST")
        self.assertEqual(code, 409)
        self.assertIn("PRUEBA", json.loads(cuerpo)["error"])  # sin nombre en config, sale de DISCO_NOMBRE
        self.assertEqual(self.falso.arranques(), [])
        self.montados.add("/prueba/datos")
        self.assertEqual(self.pedir("/api/samba/encender", "POST")[0], 200)
        self.assertEqual(self.falso.arranques()[0][-1], "nas-samba")

    def test_disco_desconectado_se_reporta_y_el_conectado_no(self):
        self.montados.discard("/prueba/extra")
        d = {x["clave"]: x for x in self.estado()["discos"]}
        self.assertFalse(d["extra"]["montado"])
        self.assertTrue(d["sistema"]["montado"])
        self.assertIn("libre_gb", d["sistema"])

    def test_montado_real_carpeta_del_sistema_no_cuenta_y_otro_sistema_de_archivos_si(self):
        panel = cargar_panel()
        carpeta = Path(tempfile.mkdtemp(dir=Path.home()))  # mismo disco que $HOME: "carpeta vacía"
        try:
            self.assertFalse(panel.montado(str(carpeta)))
            self.assertFalse(panel.montado(str(carpeta / "no-existe")))
            self.assertTrue(panel.montado("/proc"))  # otro sistema de archivos
            self.assertTrue(panel.montado("/"))
        finally:
            carpeta.rmdir()


class DiscoNoDefinido(Base):
    CONFIG = {**CONFIG, "servicios": {"syncthing": {"discos": ["inventado"]}}}

    def test_disco_que_config_no_define_cuenta_como_faltante(self):
        self.assertEqual(self.pedir("/api/syncthing/encender", "POST")[0], 409)
        self.assertEqual(self.falso.arranques(), [])
        self.assertEqual(self.pedir("/api/archivos/encender", "POST")[0], 200)


class Encendido(Base):
    def test_servicio_o_accion_inexistente_se_niega(self):
        self.assertEqual(self.pedir("/api/inventado/encender", "POST")[0], 404)
        self.assertEqual(self.pedir("/api/samba/borrar", "POST")[0], 404)
        self.assertEqual(self.falso.comandos, [])

    def test_enciende_en_orden_y_apaga_al_reves(self):
        self.assertEqual(self.pedir("/api/immich/encender", "POST")[0], 200)
        self.assertEqual(self.pedir("/api/immich/apagar", "POST")[0], 200)
        units = ["immich-postgres", "immich-redis", "immich-ml", "immich-server"]
        start = next(c for c in self.falso.comandos if "start" in c)
        stop = next(c for c in self.falso.comandos if "stop" in c)
        self.assertEqual(start[-4:], units)
        self.assertEqual(stop[-4:], units[::-1])

    def test_arranca_con_la_pc_sale_de_systemd(self):
        self.falso.wants = "nas-panel.service samba-autoarranque.service"
        g = self.grupos()
        self.assertTrue(g["samba"]["con_la_pc"])
        self.assertFalse(g["immich"]["con_la_pc"])
        self.assertFalse(g["syncthing"]["con_la_pc"])


class Bitacora(Base):
    def test_anota_lo_hecho_y_lo_rechazado(self):
        self.pedir("/api/samba/encender", "POST")
        self.montados.discard("/prueba/datos")
        self.pedir("/api/immich/encender", "POST")
        code, cuerpo = self.pedir("/api/bitacora")
        b = json.loads(cuerpo)
        self.assertEqual(code, 200)
        self.assertEqual(len(b), 2)
        self.assertEqual((b[1]["usuario"], b[1]["accion"], b[1]["resultado"]), (USUARIO, "encender", "hecho"))
        self.assertEqual(b[1]["servicio"], "Carpetas de red (Samba)")
        self.assertTrue(b[0]["resultado"].startswith("rechazado"))
        self.assertEqual(b[1]["ip"], "127.0.0.1")

    def test_no_anota_peticiones_sin_login_ni_inexistentes(self):
        self.pedir("/api/samba/encender", "POST", usuario=None)
        self.pedir("/api/inventado/encender", "POST")
        self.assertEqual(json.loads(self.pedir("/api/bitacora")[1]), [])


class Estado(Base):
    def test_red_sale_del_env(self):
        red = self.estado()["red"]
        self.assertEqual(red["nas_ip"], "192.0.2.10")
        self.assertEqual(red["nextcloud_url"], "")
        self.assertFalse(red["vm"])

    def test_personas_pc_y_docker(self):
        e = self.estado()
        p = {x["clave"]: x for x in e["personas"]}
        self.assertEqual(p["ana"]["apps"][0], {"servicio": "immich", "nota": "Con tu cuenta"})
        self.assertEqual(p["nuevo"]["apps"], [])
        self.assertTrue(0 <= e["pc"]["cpu_pct"] <= 100)
        self.assertGreater(e["pc"]["ram_total_gb"], 0)
        self.assertEqual(e["docker"], [{"nombre": "web-1", "corriendo": True}, {"nombre": "viejo", "corriendo": False}])

    def test_sin_nextcloud_ni_vm_no_aparecen_ni_en_las_personas(self):
        e = self.estado()
        servicios = {g["clave"] for g in e["grupos"]}
        self.assertFalse(servicios & {"nextcloud", "vm", "guacamole"})
        p = {x["clave"]: x for x in e["personas"]}
        self.assertEqual([a["servicio"] for a in p["ana"]["apps"]], ["immich", "samba"])
        self.assertEqual([a["servicio"] for a in p["luis"]["apps"]], ["immich"])
        self.assertTrue(all(a["servicio"] in servicios for x in e["personas"] for a in x["apps"]))


class ConNextcloudYVM(Base):
    ENV = ENV.replace("VM_NOMBRE=", "VM_NOMBRE=win\nVM_IP=192.0.2.20\nNEXTCLOUD_URL=https://nas.ejemplo.ts.net:8443")

    def test_aparecen_con_su_direccion_y_en_las_personas(self):
        g = self.grupos()
        self.assertEqual(g["nextcloud"]["url"], "https://nas.ejemplo.ts.net:8443")
        self.assertIn("internet", g["nextcloud"]["acceso"])
        self.assertIn("vm", g)
        self.assertEqual(self.panel.GRUPOS["guacamole"]["units"], ["nas-guacd", "nas-guacamole"])
        self.assertEqual(self.panel.VM_RDP, ("192.0.2.20", 3389))
        p = {x["clave"]: x for x in self.estado()["personas"]}
        self.assertEqual([a["servicio"] for a in p["ana"]["apps"]], ["immich", "nextcloud", "samba"])
        self.assertEqual([a["servicio"] for a in p["luis"]["apps"]], ["immich", "vm", "guacamole"])

    def test_nextcloud_enciende_en_orden_y_no_sin_disco(self):
        self.montados.discard("/prueba/datos")
        self.assertEqual(self.pedir("/api/nextcloud/encender", "POST")[0], 409)
        self.montados.add("/prueba/datos")
        self.assertEqual(self.pedir("/api/nextcloud/encender", "POST")[0], 200)
        self.assertEqual(self.falso.arranques()[0][-3:], ["nextcloud-db", "nextcloud-redis", "nextcloud"])


class ConfigDeLaCasa(unittest.TestCase):
    def test_sin_config_json_usa_el_ejemplo_y_con_el_usa_el_propio(self):
        ejemplo = json.loads((RAIZ / "panel/config.example.json").read_text())
        panel = cargar_panel(config=None)
        self.assertEqual(set(panel.PERSONAS), set(ejemplo["personas"]))
        panel = cargar_panel()
        self.assertEqual(set(panel.PERSONAS), {"ana", "luis", "nuevo"})

    def test_config_ajusta_acceso_pero_no_puede_cambiar_los_comandos(self):
        panel = cargar_panel(config={**CONFIG, "servicios": {"syncthing": {
            "acceso": ["casa"], "units": ["otra-cosa"], "url": "http://malo"}}})
        self.assertEqual(panel.GRUPOS["syncthing"]["acceso"], ["casa"])
        self.assertEqual(panel.GRUPOS["syncthing"]["units"], ["nas-syncthing"])
        self.assertEqual(panel.GRUPOS["syncthing"]["url"], ":8384")


class Paginas(Base):
    def test_raiz_es_el_inicio_servicios_el_panel_y_ayuda_la_guia(self):
        self.assertIn("¿De quién?", self.pedir("/")[1].decode())
        self.assertEqual(self.pedir("/inicio")[1], self.pedir("/")[1])  # compatibilidad con enlaces viejos
        self.assertIn("Panel del NAS", self.pedir("/servicios")[1].decode())
        self.assertIn("Agregar a alguien", self.pedir("/ayuda")[1].decode())
        self.assertEqual(self.pedir("/no-existe")[0], 404)

    def test_ninguna_pagina_se_ve_sin_login(self):
        for ruta in ("/", "/inicio", "/servicios", "/ayuda", "/api/bitacora"):
            self.assertEqual(self.pedir(ruta, usuario=None)[0], 401, ruta)

    def test_las_paginas_no_llevan_direcciones_escritas_y_piden_solo_datos_que_existen(self):
        import re
        red = self.estado()["red"]
        for html in (RAIZ / "panel").glob("*.html"):
            t = html.read_text()
            ips = set(re.findall(r"\b\d{1,3}(?:\.\d{1,3}){3}\b", t)) - {"127.0.0.1"}
            self.assertEqual(ips, set(), html.name)
            self.assertNotRegex(t, r"[a-z0-9-]+\.[a-z0-9-]+\.ts\.net", html.name)
            self.assertLessEqual(set(re.findall(r'data-red="([a-z_]+)"', t)), set(red), html.name)


if __name__ == "__main__":
    unittest.main()
