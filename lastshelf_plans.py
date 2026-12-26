# SPDX-License-Identifier: AGPL-3.0-or-later
"""Calcula y continúa los planes de descarga."""

import contextlib
import os
import re
import threading
import time

import lastshelf_nucleo as fa


# de qué colección viene un torrent, por un trozo de su ruta (gana el primero que encaje)
COLECCIONES = [("zlib3", "Z-Library 3"), ("pilimi-zlib", "Z-Library"), ("/zlib/", "Z-Library"),
               ("libgen_rs_non_fic", "Libgen.rs non-fiction"), ("libgen_rs_fic", "Libgen.rs fiction"),
               ("libgen_li_fiction_rus", "Libgen.li Russian fiction"), ("libgen_li_fic", "Libgen.li fiction"),
               ("libgen_li_non_fic", "Libgen.li non-fiction"), ("libgen_li_comics", "Libgen.li comics"),
               ("libgen_li_magazines", "Libgen.li magazines"), ("duxiu", "DuXiu"), ("scihub", "Sci-Hub"),
               ("upload_files", "Community uploads"), ("nexusstc", "Nexus/STC"), ("magzdb", "MagzDB"),
               ("hathitrust", "HathiTrust"), ("/ia/", "Internet Archive"), ("ia2_", "Internet Archive"),
               ("libgen_li_standarts", "Libgen.li standards"), ("world_lending_library", "World Lending Library")]


def coleccion_de(ruta_t):
    """Nombre legible de la colección: «external/libgen_rs_fic/f_1.torrent» -> «Libgen.rs fiction»."""
    for trozo, nombre in COLECCIONES:
        if trozo in ruta_t:
            return nombre
    partes = ruta_t.split("/")
    carpeta = partes[-2] if len(partes) > 1 else ""
    if carpeta.endswith("__aacid") and partes[-1].count("__") >= 2:  # «…__aacid__upload_files_x__fecha»
        carpeta = partes[-1].split("__")[2]
    return carpeta.replace("_", " ").replace("-", " ").strip().title()


def libros_del_plan(plan, quiero):
    """{md5: {estado, btih, ruta, coleccion, bytes}} con lo que ya trae el plan. estado: "listo" (archivo suelto
    del torrent), "paquete" (dentro de un .tar/.zip) o "sin_torrent". bytes es null si no se sabe. Lo que no
    se puede emparejar con un md5 (claves aacid, ids de zlib) no sale: la interfaz lo da por «sin revisar»."""
    es_md5 = re.compile(r"[0-9a-f]{32}").fullmatch
    quiero = {k.lower() for k in quiero or {}}
    libros = {}
    for x in plan.get("torrents") or []:
        base = {"btih": (x.get("btih") or "").lower(), "ruta": x.get("ruta") or "", "coleccion": coleccion_de(x.get("ruta") or "")}
        paquete = bool(x.get("piezas") or x.get("contenedor"))
        uno = x.get("bytes") if x.get("archivos") == 1 else None  # un solo archivo elegido: ese es su tamaño
        for lb in x.get("libros") or []:  # libros dentro de paquetes (motor de piezas)
            md5 = str(lb.get("md5") or "").lower()
            if es_md5(md5):
                libros.setdefault(md5, dict(base, estado="paquete", bytes=lb.get("tam") or uno))
        for k in x.get("claves") or []:
            md5 = str(k).lower()
            if es_md5(md5):
                libros.setdefault(md5, dict(base, estado="paquete" if paquete else "listo", bytes=uno))
    # sin_torrent: el plan solo trae cuántos. Los md5 pedidos en este plan que no salen son los que faltan más
    # los que llegan con otra clave (ids de zlib, aacid). Si son tantos como sin_torrent, no hay de los
    # segundos: los de «Quiero» entre ellos son justo los que faltan. Antes se exigía cero dudosos, y un solo archivo de zlib con su id dejaba el
    # libro que falta en «No empezado» para siempre.
    res = plan.get("resumen") or {}
    sin = res.get("sin_torrent") or {}
    pedidos = {str(m).lower() for r in (plan.get("reglas") or {}).get("siempre") or [] for m in r.get("md5") or []}
    faltan = sorted((quiero & pedidos) - set(libros))
    if sin.get("archivos") and faltan and len(pedidos - set(libros)) == sin["archivos"]:
        for md5 in faltan:
            libros[md5] = {"estado": "sin_torrent", "bytes": sin.get("bytes") if len(faltan) == 1 else None}
    return libros


class Planes:
    def __init__(self, leer_json, guardar_json, ruta, config, remoto, espacio_libre, pendientes, descargar):
        self._leer_json = leer_json
        self._guardar_json = guardar_json
        self._ruta = ruta
        self._config = config
        self._remoto = remoto
        self._espacio_libre = espacio_libre
        self._pendientes = pendientes
        self._descargar = descargar
        self._auto_lock = threading.RLock()
        self._libros = {"llave": None, "libros": {}}  # el plan no cambia entre peticiones: no recalcular cada vez

    def reglas_finales(self):
        """Las reglas del usuario + sus listas: 'quiero' va a 'siempre', 'no quiero' a 'excluir'."""
        r = self._leer_json("reglas.json", {"incluir": [], "excluir": [], "siempre": []})
        listas = self._leer_json("listas.json", {"quiero": {}, "no_quiero": {}})
        r = {k: [x for x in (r.get(k) or []) if x] for k in ("incluir", "excluir", "siempre")}
        if listas.get("quiero"):
            r["siempre"].append({"md5": sorted(listas["quiero"])})
        if listas.get("no_quiero"):
            r["excluir"].append({"md5": sorted(listas["no_quiero"])})
        return r

    def enviados(self):
        """Torrents of this same plan already sent to download, from the parts before. A plan too big for one answer
        comes in parts, and this is how we ask for the next one."""
        x = self._leer_json("plan_sent.json", {})
        return x.get("torrents", []) if x.get("rules") == self.reglas_finales() else []

    def _marcar_enviados(self, hashes):
        self._guardar_json("plan_sent.json", {"rules": self.reglas_finales(), "torrents": sorted(set(self.enviados()) | set(hashes))})

    # --- plans too big for one go -------------------------------------------------
    # The server cuts them in parts (the torrents closest to disappearing first) and we follow them by ourselves: when a
    # part is nearly done we ask for the next one, until the plan ends or the disk is almost full. plan_auto.json keeps
    # where we are, so it goes on after closing the app.
    def auto(self, **changes):
        with self._auto_lock:
            a = self._leer_json("plan_auto.json", {})
            if changes:
                a.update(changes)
                self._guardar_json("plan_auto.json", a)
            return a

    def _que_caben(self, torrents):
        """The first ones that fit in the disk."""
        room = self._espacio_libre()
        if room is None:
            return [x["btih"].lower() for x in torrents]
        out = []
        for x in torrents:
            need = max(x.get("bytes_piezas") or 0, x.get("bytes") or 0)
            if need <= room:
                room -= need
                out.append(x["btih"].lower())
        return out

    def continuar(self, t):
        """Sends what is left of the current part, or asks for the next one. Used by the button and by the loop."""
        plan = self._leer_json("plan.json", None)
        left = lambda p: [x for x in p["torrents"] if x.get("btih") and x["btih"].lower() not in set(self.enviados())]
        if not plan or plan.get("reglas") != self.reglas_finales():
            self.auto(on=False, state="changed")
            raise RuntimeError("Tus reglas o listas cambiaron desde que calculaste el plan: vuelve a calcularlo.")
        rest = left(plan)
        if not rest and (plan.get("resumen") or {}).get("part"):
            self.calcular(t, bool(self.auto().get("packages")), True)
            rest = left(self._leer_json("plan.json", {"torrents": []}))
        if not rest:
            self.auto(on=False, state="done")
            return
        now = self._que_caben(rest)
        if not now:
            self.auto(state="full", checked=time.time())
            t.escribir("The disk is almost full: the plan goes on by itself when there is room.")
            return
        books = sum(x.get("archivos") or 0 for x in rest if x["btih"].lower() in set(now))
        self._descargar(t, 0, set(now))
        if t.parar.is_set():
            self.auto(on=False, state="stopped")
            return
        self._marcar_enviados(now)
        a = self.auto()
        self.auto(state="downloading", books=(a.get("books") or 0) + books, current=now, left=None, moved=time.time(), checked=time.time())

    def seguir_en_segundo_plano(self, tarea):
        """Every couple of minutes: is it time for the next part?"""
        while True:
            time.sleep(120)
            try:
                a = self.auto()
                if not a.get("on") or tarea.activa:
                    continue
                if a.get("state") == "full":
                    if time.time() - (a.get("checked") or 0) < 1800:
                        continue
                else:
                    pend = dict(self._pendientes())
                    here, total = [h for h in a.get("current") or [] if h in pend], sum(pend.values())
                    if total != a.get("left"):
                        a = self.auto(left=total, moved=time.time())
                    # nearly done, or stuck for hours on torrents nobody shares now (they stay, in case someone comes back)
                    near = len(here) <= max(5, len(a.get("current") or []) // 10)
                    stuck = time.time() - (a.get("moved") or 0) > 3 * 3600 and len(pend) < 200
                    if not near and not stuck:
                        continue
                with contextlib.suppress(RuntimeError):  # another task started meanwhile
                    tarea.empezar("Seguir el plan", self.continuar)
            except Exception as e:  # noqa: BLE001 - no network or no qBittorrent now: next time
                self.auto(note=str(e)[:200])

    def pedir(self, t, pedido):
        """Sends the rules to the catalog and waits for the plan."""
        tid, antes = self._remoto("/api/plan", pedido)["trabajo"], ""
        while True:
            r = self._remoto(f"/api/job/{tid}", timeout=600)
            if r["estado"] == "listo":
                plan = r["resultado"]
                good = [x for x in plan["torrents"] if not x.get("btih") or fa.torrent_id(x["btih"], x.get("magnet"))]
                if len(good) < len(plan["torrents"]):
                    t.escribir(f"The server sent {len(plan['torrents']) - len(good)} torrent(s) with a wrong id: skipped.")
                    plan["torrents"] = good
                return plan
            if r["estado"] == "error":
                raise RuntimeError(r.get("error"))
            linea = f"  {r['estado']}: {r['leidos']:,} registros revisados, {r['elegidos']:,} elegidos"
            if linea != antes:
                t.escribir(linea)
                antes = linea
            time.sleep(2)

    def calcular(self, t, contenedores, next_part=False):
        reglas = self.reglas_finales()
        if not any(reglas.values()):
            with contextlib.suppress(OSError):
                os.remove(self._ruta("plan.json"))  # no dejar a la vista un plan de antes
            raise RuntimeError("No has elegido nada todavía: marca libros con «Quiero» o crea reglas.")
        t.escribir("Enviando tus reglas al servidor...")
        import motor_piezas as mp
        piezas = bool(self._config().get("piezas", True)) and mp.disponible() and not contenedores
        pedido = {"reglas": reglas, "contenedores": contenedores, "piezas": piezas}
        if next_part:
            pedido["skip"] = self.enviados()
        plan = self.pedir(t, pedido)
        plan["reglas"] = reglas
        plan["metodo"] = self._config().get("metodo_descarga")  # los planes de versiones anteriores no lo llevan (ver qbit_usado)
        self._guardar_json("plan.json", plan)
        res = plan["resumen"]
        t.datos = {"resumen": res, "torrents": [{k: v for k, v in x.items() if k not in ("claves", "libros")} for x in plan["torrents"][:200]]}
        t.escribir(f"Plan listo: {res['archivos']:,} archivos, {fa.humano(res['bytes'])}, {res['torrents']:,} torrents.")

    def resumen(self):
        plan = self._leer_json("plan.json", None)
        if not plan:
            return {}
        viejo = plan.get("reglas") != self.reglas_finales()  # cambiaste reglas o listas después de calcularlo
        return {
            "resumen": plan.get("resumen"),
            "creado": plan.get("creado"),
            "desactualizado": viejo,
            "auto": {k: v for k, v in self.auto().items() if k != "current"},
            "torrents": [{k: v for k, v in x.items() if k not in ("claves", "libros")}
                         for x in plan["torrents"][:200]],
            "libros": self.libros(plan),
        }

    def libros(self, plan):
        """libros_del_plan(), guardado mientras plan.json y listas.json no cambien."""
        llave = tuple(os.path.getmtime(self._ruta(n)) if os.path.exists(self._ruta(n)) else 0 for n in ("plan.json", "listas.json"))
        if self._libros["llave"] != llave:
            quiero = self._leer_json("listas.json", {}).get("quiero") or {}
            self._libros.update(llave=llave, libros=libros_del_plan(plan, quiero))
        return self._libros["libros"]

    def enviar(self, t, n):
        plan = self._leer_json("plan.json", {})
        part = (plan.get("resumen") or {}).get("part")
        if not part or n:  # it all fits in one go, or only the first N were asked for
            return self._descargar(t, n)
        if not self.auto().get("on"):
            prev = (plan["resumen"].get("previous_parts") or {}).get("books") or 0
            self.auto(on=True, state="downloading", books=prev, total=part["total_books"] + prev, note="",
                      packages=bool(plan["resumen"].get("paquetes_incluidos", {}).get("torrents")))
        self.continuar(t)
