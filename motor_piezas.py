# SPDX-License-Identifier: AGPL-3.0-or-later
"""
motor_piezas.py - Baja libros sueltos que viven DENTRO de paquetes .tar/.zip de un torrent.

En vez de bajar el paquete entero (cientos de GB), pide solo las piezas del torrent que
cubren el libro, lo extrae, comprueba su md5 y lo deja en tu carpeta. Esas piezas se
quedan y se siguen compartiendo (sembrando) mientras el programa esté abierto.

Usa libtorrent (pip install libtorrent). Guarda su estado en data/pieces/.
"""
import hashlib
import json
import os
import struct
import threading
import time
import zlib

try:
    import libtorrent as lt
except ImportError:  # el resto del programa funciona sin esto
    lt = None

PRIO = 7  # prioridad alta para las piezas que sí queremos


def disponible():
    return lt is not None


class Motor:
    def __init__(self, dir_datos, carpeta_libros, puerto=6891, nombre_de=None, escribir=print, vecinos=None):
        if lt is None:
            raise RuntimeError("Falta libtorrent: instala con «pip install libtorrent».")
        self.dir = dir_datos
        self.dir_paquetes = os.path.join(dir_datos, "paquetes")
        self.dir_resume = os.path.join(dir_datos, "resume")
        self.carpeta = carpeta_libros
        self.nombre_de = nombre_de or (lambda libro: f"{libro['md5']}.{libro.get('extension') or 'bin'}")
        self.escribir = escribir
        # vecinos(ruta, rangos) -> libros que caben completos en esos bytes ("extras"); None = no buscar
        self.vecinos = vecinos
        self.revisado_regalos = {}  # btih -> nº de piezas que teníamos la última vez
        for d in (self.dir_paquetes, self.dir_resume, self.carpeta):
            os.makedirs(d, exist_ok=True)
        self.lock = threading.RLock()
        self.trabajos = {}  # btih -> {"ruta","magnet","libros":{md5: libro}}
        self.handles = {}
        self.aplicado = set()
        self.ses = lt.session({
            "listen_interfaces": f"0.0.0.0:{puerto},[::]:{puerto}",
            "enable_dht": True, "enable_lsd": True, "enable_upnp": True, "enable_natpmp": True,
            "alert_mask": lt.alert.category_t.error_notification | lt.alert.category_t.status_notification
                          | lt.alert.category_t.storage_notification,
            "user_agent": "Last Shelf/1.0 libtorrent/" + lt.__version__,
        })
        self._cargar()
        self.vivo = True
        threading.Thread(target=self._bucle, daemon=True).start()

    # ------------------------------------------------------------------ estado en disco
    def _ruta_estado(self):
        return os.path.join(self.dir, "piezas.json")

    def _guardar(self):
        with self.lock:
            datos = {h: {"ruta": t["ruta"], "magnet": t["magnet"], "libros": list(t["libros"].values()),
                         "rangos": t.get("rangos") or {}}
                     for h, t in self.trabajos.items()}
        tmp = self._ruta_estado() + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(datos, fh, ensure_ascii=False)
        os.replace(tmp, self._ruta_estado())

    def _cargar(self):
        try:
            with open(self._ruta_estado(), encoding="utf-8") as fh:
                datos = json.load(fh)
        except (OSError, ValueError):
            datos = {}
        for h, t in datos.items():
            self.trabajos[h] = {"ruta": t["ruta"], "magnet": t["magnet"], "libros": {x["md5"]: x for x in t["libros"]},
                                "rangos": t.get("rangos") or {}}
            self._anadir_handle(h)

    # ------------------------------------------------------------------ torrents
    def _anadir_handle(self, h):
        t = self.trabajos[h]
        resume = os.path.join(self.dir_resume, h + ".fastresume")
        atp = None
        if os.path.exists(resume):
            try:
                with open(resume, "rb") as fh:
                    atp = lt.read_resume_data(fh.read())
            except Exception:  # noqa: BLE001
                atp = None
        if atp is None:
            atp = lt.parse_magnet_uri(t["magnet"])
            # modo "solo subir" hasta tener los metadatos y marcar qué piezas queremos
            atp.flags |= lt.torrent_flags.upload_mode
        atp.save_path = os.path.join(self.dir_paquetes, h)
        atp.flags &= ~lt.torrent_flags.paused
        atp.flags &= ~lt.torrent_flags.auto_managed
        self.handles[h] = self.ses.add_torrent(atp)

    def agregar(self, torrent):
        """torrent: {"ruta","btih","magnet","libros":[{md5,inicio,fin,cab,archivo,tipo,tam,titulo,autor,extension}]}"""
        h = (torrent.get("btih") or "").lower()
        if not h or not torrent.get("magnet"):
            raise RuntimeError(f"sin magnet: {torrent.get('ruta')}")
        with self.lock:
            nuevo = h not in self.trabajos
            t = self.trabajos.setdefault(h, {"ruta": torrent["ruta"], "magnet": torrent["magnet"], "libros": {}})
            n = 0
            for lb in torrent["libros"]:
                if lb["md5"] not in t["libros"]:
                    t["libros"][lb["md5"]] = dict(lb, estado="esperando")
                    n += 1
            if nuevo:
                self._anadir_handle(h)
            self.aplicado.discard(h)  # recalcular piezas
        self._guardar()
        return n

    def donar_rango(self, ruta, btih, magnet, bloque, inicio, fin):
        """Un bloque donado: baja y comparte los bytes [inicio, fin) del torrent (posición global), sea un
        archivo gigante o muchos chicos. No se extrae nada: es para que el torrent no se pierda."""
        h = btih.lower()
        with self.lock:
            nuevo = h not in self.trabajos
            t = self.trabajos.setdefault(h, {"ruta": ruta, "magnet": magnet, "libros": {}})
            t.setdefault("rangos", {})[str(bloque)] = [int(inicio), int(fin) if fin else None]
            if nuevo:
                self._anadir_handle(h)
            self.aplicado.discard(h)
        self._guardar()

    def progreso_rangos(self, h):
        """De 0 a 1: cuánto tengo de los bloques donados de este torrent (None si aún sin metadatos)."""
        hd = self.handles.get(h)
        with self.lock:
            rangos = dict((self.trabajos.get(h) or {}).get("rangos") or {})
        if not rangos or not hd or not hd.is_valid() or not hd.status().has_metadata:
            return None
        ti = hd.torrent_file()
        piezas = set()
        for s, e in rangos.values():
            piezas.update(self._piezas_de(ti, s, e))
        return round(sum(hd.have_piece(p) for p in piezas) / max(1, len(piezas)), 3)

    @staticmethod
    def _piezas_de(ti, s, e):
        total, plen = ti.total_size(), ti.piece_length()
        s, e = min(max(0, s), total - 1), min(e or total, total)
        return range(s // plen, (max(e, s + 1) - 1) // plen + 1)

    def quitar(self, h):
        with self.lock:
            hd = self.handles.pop(h, None)
            self.trabajos.pop(h, None)
            self.aplicado.discard(h)
        if hd:
            self.ses.remove_torrent(hd, lt.session.delete_files)
        try:
            os.remove(os.path.join(self.dir_resume, h + ".fastresume"))
        except OSError:
            pass
        self._guardar()

    def _indice_archivo(self, fs, archivo):
        if archivo:
            a = archivo.replace("\\", "/").lower()
            for i in range(fs.num_files()):
                p = fs.file_path(i).replace("\\", "/").lower()
                if p == a or p.endswith("/" + a):
                    return i
            return None
        # paquete de un solo archivo (o el más grande)
        return max(range(fs.num_files()), key=fs.file_size)

    def _rango(self, lb):
        """Bytes (relativos al archivo dentro del torrent) que hay que bajar para este libro."""
        if lb.get("tipo") == "zip":
            s = lb["inicio"] - (lb.get("cab") or 30)
            e = lb.get("fin") or (lb["inicio"] + (lb.get("tam") or 0))
        else:  # tar: la cabecera de 512 bytes va justo antes de los datos
            s = max(0, lb["inicio"] - 512)
            e = lb["inicio"] + (lb.get("tam") or 0)
        return s, e

    def _aplicar(self, h):
        hd = self.handles.get(h)
        if not hd or not hd.status().has_metadata:
            return False
        ti = hd.torrent_file()
        fs, plen = ti.files(), ti.piece_length()
        prios = [0] * ti.num_pieces()
        with self.lock:
            for lb in self.trabajos[h]["libros"].values():
                if lb["estado"] in ("listo", "error"):
                    pass
                if lb.get("global"):  # posiciones contadas desde el inicio del torrent (scihub)
                    base = 0
                else:
                    i = self._indice_archivo(fs, lb.get("archivo"))
                    if i is None:
                        lb["estado"], lb["error"] = "error", f"no encuentro {lb.get('archivo')} en el torrent"
                        continue
                    base = fs.file_offset(i)
                s, e = self._rango(lb)
                lb["_s"], lb["_e"] = base + s, base + e
                lb["_p"] = list(range(lb["_s"] // plen, (max(lb["_e"], lb["_s"] + 1) - 1) // plen + 1))
                # las piezas de libros ya listos se quedan para seguir compartiéndolas
                for p in lb["_p"]:
                    prios[p] = PRIO
                if lb["estado"] == "esperando":
                    lb["estado"] = "bajando"
            for s_, e_ in (self.trabajos[h].get("rangos") or {}).values():
                for p in self._piezas_de(ti, s_, e_):
                    prios[p] = 1  # bloques donados: prioridad normal (tus libros van primero)
        hd.prioritize_pieces(prios)
        hd.unset_flags(lt.torrent_flags.upload_mode)
        hd.resume()
        self.aplicado.add(h)
        return True

    def _extraer(self, h, lb):
        hd = self.handles[h]
        hd.flush_cache()
        datos = self._leer(h, hd.torrent_file().files(), lb["_s"], lb["_e"])
        if lb.get("tipo") == "zip":
            if datos[:4] != b"PK\x03\x04":
                raise ValueError("la cabecera zip no está donde se esperaba")
            metodo, = struct.unpack("<H", datos[8:10])
            n, x = struct.unpack("<HH", datos[26:30])
            cuerpo = datos[30 + n + x:]
            if metodo == 8:
                cuerpo = zlib.decompressobj(-15).decompress(cuerpo)
            elif metodo != 0:
                raise ValueError(f"compresión zip {metodo} no soportada")
        else:
            cab = datos[:512] if lb["inicio"] >= 512 else b""
            cuerpo = datos[len(cab):]
            try:
                tam = int(cab[124:136].strip(b"\0 ") or b"0", 8) if cab else 0
            except ValueError:
                tam = 0
            if tam and tam <= len(cuerpo):
                cuerpo = cuerpo[:tam]
        if hashlib.md5(cuerpo).hexdigest() != lb["md5"]:
            raise ValueError("el md5 no coincide")
        carpeta = os.path.join(self.carpeta, "Extras") if lb.get("regalo") else self.carpeta
        os.makedirs(carpeta, exist_ok=True)
        destino = os.path.join(carpeta, self.nombre_de(lb))
        base, ext = os.path.splitext(destino)
        k = 2
        while os.path.exists(destino) and hashlib.md5(open(destino, "rb").read()).hexdigest() != lb["md5"]:
            destino = f"{base} ({k}){ext}"; k += 1
        tmp = destino + ".parcial"
        with open(tmp, "wb") as fh:
            fh.write(cuerpo)
        os.replace(tmp, destino)
        return destino

    def _leer(self, h, fs, s, e):
        """Lee los bytes [s, e) del torrent (posición global), aunque crucen de un archivo a otro."""
        partes = []
        for i in range(fs.num_files()):
            a = fs.file_offset(i)
            b = a + fs.file_size(i)
            if b <= s or a >= e:
                continue
            with open(os.path.join(self.dir_paquetes, h, fs.file_path(i)), "rb") as fh:
                fh.seek(max(s, a) - a)
                partes.append(fh.read(min(e, b) - max(s, a)))
        return b"".join(partes)

    def _revisar(self):
        cambios = False
        for h, hd in list(self.handles.items()):
            if h not in self.aplicado and not self._aplicar(h):
                continue
            with self.lock:
                pend = [lb for lb in self.trabajos.get(h, {}).get("libros", {}).values()
                        if lb["estado"] == "bajando" and "_p" in lb]
            for lb in pend:
                if all(hd.have_piece(p) for p in lb["_p"]):
                    try:
                        lb["ruta_local"] = self._extraer(h, lb)
                        lb["estado"] = "listo"
                        self.escribir(f"Listo (por piezas): {os.path.basename(lb['ruta_local'])}")
                    except Exception as e:  # noqa: BLE001
                        lb["intentos"] = lb.get("intentos", 0) + 1
                        if lb["intentos"] >= 3:
                            lb["estado"], lb["error"] = "error", str(e)
                            self.escribir(f"ERROR con {lb['md5']}: {e}")
                    cambios = True
            if self.vecinos:
                try:
                    cambios |= self._regalos(h, hd)
                except Exception as e:  # noqa: BLE001 - el servidor puede no estar
                    self.revisado_regalos[h] = -1
                    self.escribir(f"no pude buscar libros de regalo: {e}")
        if cambios:
            self._guardar()

    def _regalos(self, h, hd):
        """Las piezas bajadas traen otros libros completos: los pedimos al servidor y se extraen también."""
        st = hd.status()
        if not st.has_metadata:
            return False
        ti = hd.torrent_file()
        plen, n, total = ti.piece_length(), ti.num_pieces(), ti.total_size()
        tengo = [p for p in range(n) if hd.have_piece(p)]
        if not tengo or self.revisado_regalos.get(h) == len(tengo):
            return False
        self.revisado_regalos[h] = len(tengo)
        rangos, ini, prev = [], tengo[0], tengo[0]
        for p in tengo[1:] + [None]:
            if p is not None and p == prev + 1:
                prev = p
                continue
            rangos.append([ini * plen, min((prev + 1) * plen, total)])
            if p is not None:
                ini = prev = p
        with self.lock:
            ruta = self.trabajos[h]["ruta"]
        nuevos = 0
        for lb in self.vecinos(ruta, rangos):
            with self.lock:
                libros = self.trabajos[h]["libros"]
                if lb["md5"] not in libros:
                    libros[lb["md5"]] = dict(lb, estado="esperando", regalo=True)
                    nuevos += 1
        if nuevos:
            self.escribir(f"{nuevos} libro(s) más venían completos en esas piezas: van a la carpeta «Extras».")
            self.aplicado.discard(h)
        return bool(nuevos)

    def _bucle(self):
        ultimo_resume = time.time()
        while self.vivo:
            for a in self.ses.pop_alerts():
                if isinstance(a, lt.save_resume_data_alert):
                    h = str(a.handle.info_hash()).lower() if hasattr(a.handle, "info_hash") else None
                    try:
                        h = str(a.handle.info_hashes().v1).lower()
                    except Exception:  # noqa: BLE001
                        pass
                    if h:
                        with open(os.path.join(self.dir_resume, h + ".fastresume"), "wb") as fh:
                            fh.write(lt.write_resume_data_buf(a.params))
                elif isinstance(a, lt.metadata_received_alert):
                    self.aplicado.discard(str(a.handle.info_hashes().v1).lower())
            try:
                self._revisar()
            except Exception as e:  # noqa: BLE001
                self.escribir(f"motor de piezas: {e}")
            if time.time() - ultimo_resume > 300:
                self.guardar_resume()
                ultimo_resume = time.time()
            self.ses.wait_for_alert(2000)

    def guardar_resume(self):
        for hd in self.handles.values():
            if hd.is_valid() and hd.status().has_metadata:
                hd.save_resume_data(lt.torrent_handle.save_info_dict)

    def cerrar(self):
        self.guardar_resume()
        time.sleep(1.5)
        for a in self.ses.pop_alerts():
            if isinstance(a, lt.save_resume_data_alert):
                h = str(a.handle.info_hashes().v1).lower()
                with open(os.path.join(self.dir_resume, h + ".fastresume"), "wb") as fh:
                    fh.write(lt.write_resume_data_buf(a.params))
        self.vivo = False

    # ------------------------------------------------------------------ para la interfaz
    def estado(self):
        out, sub_total = [], 0
        with self.lock:
            for h, t in self.trabajos.items():
                hd = self.handles.get(h)
                st = hd.status() if hd and hd.is_valid() else None
                libros = list(t["libros"].values())
                sub_total += st.all_time_upload if st else 0
                out.append({
                    "btih": h, "ruta": t["ruta"],
                    "metadatos": bool(st and st.has_metadata),
                    "libros": len(libros), "listos": sum(lb["estado"] == "listo" for lb in libros),
                    "bloques_donados": len(t.get("rangos") or {}),
                    "errores": sum(lb["estado"] == "error" for lb in libros),
                    "progreso": round(st.progress * 100, 1) if st else 0,
                    "bajada": st.download_rate if st else 0, "subida": st.upload_rate if st else 0,
                    "subido_total": st.all_time_upload if st else 0,
                    "seeds": st.num_seeds if st else 0, "pares": st.num_peers if st else 0,
                    # lo que de verdad se baja: las piezas que contienen tus libros (no el paquete)
                    "quiero_bytes": st.total_wanted if st else 0, "tengo_bytes": st.total_wanted_done if st else 0,
                    "paquete_bytes": st.total if st and st.has_metadata else 0,
                    "detalle": [{k: v for k, v in lb.items() if not k.startswith("_")} for lb in libros[:200]],
                })
        return {"torrents": out, "subido_total": sub_total}

    def libros_listos(self):
        with self.lock:
            return [lb for t in self.trabajos.values() for lb in t["libros"].values()
                    if lb["estado"] == "listo" and lb.get("ruta_local")]
