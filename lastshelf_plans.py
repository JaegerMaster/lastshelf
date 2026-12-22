# SPDX-License-Identifier: AGPL-3.0-or-later
"""Calcula y continúa los planes de descarga."""

import contextlib
import os
import threading
import time

import lastshelf_nucleo as fa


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
        tid, antes = self._remoto("/api/plan", pedido)["trabajo"], ""
        while True:
            r = self._remoto(f"/api/job/{tid}", timeout=600)
            if r["estado"] == "listo":
                plan = r["resultado"]
                break
            if r["estado"] == "error":
                raise RuntimeError(r.get("error"))
            linea = f"  {r['estado']}: {r['leidos']:,} registros revisados, {r['elegidos']:,} elegidos"
            if linea != antes:
                t.escribir(linea)
                antes = linea
            time.sleep(2)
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
        }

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
