"""Servidor HTTP local do ModKit (só 127.0.0.1). A interface fica em web/."""
from __future__ import annotations

import json
import mimetypes
import os
import threading
import traceback
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from . import audio, builder, container, hud, images, kits, novos_times, rawpages, redes, teams, texts, tim
from .workspace import Workspace

WEB = os.path.join(os.path.dirname(__file__), "web")
# Estádios: código do arquivo STAGE/FLD_<código><variante>.DAT -> nome padrão.
# O jogo não guarda nomes de estádio em texto (só "STADIUM SELECT"); o nome dado
# aqui é um rótulo do ModKit.
STADIUMS = {"JAP": "Japão", "USA": "EUA", "SPA": "Espanha", "ITA": "Itália",
            "ENG": "Inglaterra", "GER": "Alemanha", "BRA": "Brasil", "NIG": "Nigéria"}
VARIANTS = {"0": "variante 1", "1": "variante 2", "2": "variante 3"}
TIMES_PKG, TIMES_VER, TIMES_FEATURE = "iss.times-novos", "1.0.0", "times"


class Api:
    def __init__(self, ws: Workspace):
        self.ws = ws
        self.extract_progress = None
        self._png_cache: dict = {}
        self._png_lock = threading.Lock()

    # ---- geral ---------------------------------------------------------
    def state(self, q, body):
        ws = self.ws
        idx = ws.index() if ws.extracted else None
        return {
            "config": ws.config,
            "data_dir": ws.root,
            "extracted": ws.extracted,
            "known_disc": idx["known_disc"] if idx else None,
            "file_count": len(idx["files"]) if idx else 0,
            "mods": ws.list_mods(),
            "whisper": audio.whisper_available(),
            "extract_progress": self.extract_progress,
        }

    def config(self, q, body):
        for k in ("cue", "game_dir"):
            if k in body:
                self.ws.config[k] = body[k].strip().strip('"')
        self.ws.save_config()
        return self.state(q, {})

    def extract(self, q, body):
        def prog(i, n, path):
            self.extract_progress = {"i": i, "n": n, "path": path}
        idx = self.ws.extract(prog)
        self.extract_progress = None
        return {"files": len(idx["files"]), "known_disc": idx["known_disc"]}

    # ---- mods ----------------------------------------------------------
    def mod_create(self, q, body):
        folder = self.ws.create_mod(body["name"], body.get("author", ""), body.get("description", ""))
        return {"folder": folder}

    def mod_meta(self, q, body):
        from .workspace import write_mod_meta
        write_mod_meta(self.ws.mod_dir(q["mod"]), body)
        return {"ok": True}

    def mod_build(self, q, body):
        rep = builder.build(self.ws, q["mod"], install=body.get("install", True),
                            enable=body.get("enable", True))
        return rep.to_json()

    def mod_enable(self, q, body):
        gd = self.ws.config.get("game_dir")
        meta = [m for m in self.ws.list_mods() if m["folder"] == q["mod"]][0]
        builder.set_enabled(gd, builder.package_id(q["mod"]), meta["version"], bool(body.get("enabled")))
        return {"ok": True}

    # ---- arquivos ------------------------------------------------------
    def files(self, q, body):
        mod = q.get("mod")
        modded = set()
        if mod:
            from .workspace import iter_mod_files
            modded = {p for p, _ in iter_mod_files(self.ws.mod_dir(mod))}
        return [dict(f.to_json(), modded=p in modded, form2=f.is_form2)
                for p, f in sorted(self.ws.files().items())]

    def file_put(self, q, body_raw):
        changed = self.ws.write_mod_file(q["mod"], q["path"].upper(), body_raw)
        return {"changed": changed}

    def file_revert(self, q, body):
        p = self.ws.mod_file_path(q["mod"], q["path"].upper())
        if os.path.exists(p):
            os.remove(p)
        return {"ok": True}

    # ---- textos --------------------------------------------------------
    def texts_get(self, q, body):
        return texts.entries(self.ws, q.get("mod"))

    def texts_save(self, q, body):
        return texts.apply(self.ws, q["mod"], body["edits"])

    # ---- áudio ---------------------------------------------------------
    def audio_banks(self, q, body):
        return [dict(b, rate=audio.rate_for(self.ws, b["path"])) for b in audio.banks(self.ws)]

    def audio_clips(self, q, body):
        return audio.clip_list(self.ws, q["path"], q.get("mod"))

    def audio_rate(self, q, body):
        r = self.ws.config.setdefault("audio_rates", {})
        r[body["path"]] = int(body["rate"])
        self.ws.save_config()
        return {"ok": True}

    def audio_transcript(self, q, body):
        audio.save_transcript(self.ws, body["key"], {"text": body.get("text", ""),
                                                     "segments": body.get("segments", []),
                                                     "auto": False})
        return {"ok": True}

    def audio_auto(self, q, body):
        if not audio.whisper_available():
            raise RuntimeError("Instale a transcrição automática: py -m pip install faster-whisper")
        return audio.auto_transcribe(self.ws, q["path"], int(q["index"]), q.get("lang", "en"))

    def audio_replace(self, q, raw):
        return audio.replace_clip(self.ws, q["mod"], q["path"], int(q["index"]), raw)

    def audio_restore(self, q, body):
        audio.restore_clip(self.ws, q["mod"], q["path"], int(q["index"]))
        return {"ok": True}

    # ---- imagens -------------------------------------------------------
    # entry = "tim:<offset>" para TIM solto, ou caminho no contêiner ("0/2") para PIC
    def image_files(self, q, body):
        """Arquivos que contêm imagens, com a contagem (cacheado)."""
        if not hasattr(self, "_img_files"):
            out = []
            for p, f in sorted(self.ws.files().items()):
                if f.is_form2 or p.startswith("SOUND/") or p.endswith((".STR", ".PAD")):
                    continue
                data = self.ws.read_original(p)
                n = len(images.file_images(data)) + len(tim.find_tims(data)) + len(rawpages.entries_for(p))
                if n:
                    out.append({"path": p, "count": n})
            self._img_files = out
        return self._img_files

    def image_list(self, q, body):
        data = self.ws.read_effective(q.get("mod"), q["path"].upper())
        out = [{"entry": f"tim:{o}", "width": tim.parse(data, o).width,
                "height": tim.parse(data, o).height, "depth": tim.parse(data, o).bpp}
               for o in tim.find_tims(data)]
        return out + [dict(i, entry=i["entry"]) for i in images.file_images(data)]

    def _entries(self, path: str) -> list[dict]:
        data = self.ws.read_original(path)
        out = [{"entry": f"tim:{o}", "width": tim.parse(data, o).width,
                "height": tim.parse(data, o).height, "depth": tim.parse(data, o).bpp}
               for o in tim.find_tims(data)]
        return rawpages.entries_for(path) + out + [{"entry": i["entry"], "width": i["width"], "height": i["height"],
                                                    "depth": i["depth"]} for i in images.file_images(data)]

    def _edited_entries(self, mod: str | None, path: str, entries: list[dict]) -> list[str]:
        """Imagens deste arquivo que o mod trocou."""
        if not mod or not os.path.exists(self.ws.mod_file_path(mod, path)):
            return []
        orig, cur = self.ws.read_original(path), self.ws.read_effective(mod, path)
        out = []
        for e in entries:
            try:
                rp = rawpages.page_for(path, e["entry"])
                if rp is not None:
                    if rawpages.edited(self.ws, mod, rp):
                        out.append(e["entry"])
                elif e["entry"].startswith("tim:"):
                    o = int(e["entry"][4:])
                    n = tim.parse(orig, o).raw_len
                    if orig[o:o + n] != cur[o:o + n]:
                        out.append(e["entry"])
                elif container.get(orig, e["entry"]) != container.get(cur, e["entry"]):
                    out.append(e["entry"])
            except Exception:
                out.append(e["entry"])
        return out

    def image_all(self, q, body):
        """Todas as imagens do jogo, agrupadas por arquivo (a lista é cacheada)."""
        if not hasattr(self, "_img_all"):
            self._img_all = []
            for f in self.image_files(q, body):
                self._img_all.append({"path": f["path"], "images": self._entries(f["path"])})
        mod = q.get("mod")
        return [dict(g, edited=self._edited_entries(mod, g["path"], g["images"])) for g in self._img_all]

    def stadiums(self, q, body):
        names = self.ws.config.get("stadium_names", {})
        groups: dict[str, dict] = {}
        for p in sorted(self.ws.files()):
            if p.startswith("STAGE/FLD_") and p.endswith(".DAT"):
                code = p[len("STAGE/FLD_"):-len(".DAT")]
                g = groups.setdefault(code[:3], {
                    "code": code[:3], "default_name": STADIUMS.get(code[:3], code[:3]),
                    "name": names.get(code[:3]) or STADIUMS.get(code[:3], code[:3]), "variants": []})
                ents = self._entries(p)
                g["variants"].append({"variant": code[3:], "label": VARIANTS.get(code[3:], code[3:]),
                                      "path": p, "entries": ents,
                                      "edited": self._edited_entries(q.get("mod"), p, ents)})
        for g in groups.values():
            g["variants"].sort(key=lambda v: v["variant"])
        return sorted(groups.values(), key=lambda g: g["name"])

    def stadium_extras(self, q, body):
        """Texturas comuns a todos os estádios (páginas cruas: trave e rede)."""
        out = []
        for k, p in rawpages.PAGES.items():
            path = p["copies"][0][0]
            ents = rawpages.entries_for(path)
            out.append({"id": k, "name": p["name"], "path": path, "entries": ents,
                        "copies": [c[0] for c in p["copies"]],
                        "edited": self._edited_entries(q.get("mod"), path, ents)})
        return out

    def redes_get(self, q, body):
        """Tipos de rede (perfis da figura) e o que está gravado no mod atual."""
        return {"atual": redes.current(self.ws, q.get("mod")),
                "tipos": [{"id": k, "nome": redes.PROFILES[k]["nome"]} for k in redes.ORDER]}

    def redes_apply(self, q, body):
        mod = q.get("mod")
        if not mod:
            raise ValueError("escolha ou crie um mod antes de trocar a rede")
        r = redes.apply(self.ws, mod, str(body.get("tipo") or "original"))
        with self._png_lock:
            self._png_cache.clear()
        return r

    def redes_preview(self, q) -> bytes:
        key = q.get("tipo") or "original"
        if key not in redes.PROFILES:
            raise ValueError("tipo de rede desconhecido")
        pal = rawpages._palette(self.ws, q.get("mod") or None, rawpages.PAGES["trave"])
        return redes.preview_png(key, q.get("vista") or "B", int(q.get("escala") or 2), pal)

    def stadium_name(self, q, body):
        code = str(body["code"]).upper()[:3]
        name = str(body.get("name") or "").strip()[:40]
        names = self.ws.config.setdefault("stadium_names", {})
        if name and name != STADIUMS.get(code):
            names[code] = name
        else:
            names.pop(code, None)
        self.ws.save_config()
        return {"name": name or STADIUMS.get(code, code)}

    def image_png(self, q):
        mod = None if q.get("orig") == "1" else q.get("mod")
        path = q["path"].upper()
        entry = q["entry"]
        rp = rawpages.page_for(path, entry)
        if rp is not None:
            return rawpages.to_png(self.ws, mod, rp)
        # Cache das imagens que vêm do disco original (a maioria): a aba Imagens
        # pede milhares de miniaturas.
        modded = bool(mod) and os.path.exists(self.ws.mod_file_path(mod, path))
        key = (path, entry)
        if not modded:
            with self._png_lock:
                hit = self._png_cache.get(key)
            if hit is not None:
                return hit
        data = self.ws.read_effective(mod if modded else None, path)
        if entry.startswith("tim:"):
            out = tim.to_png(data, int(entry[4:]))
        else:
            out = images.export_png(data, entry)
        if not modded:
            with self._png_lock:
                if len(self._png_cache) > 12000:
                    self._png_cache.clear()
                self._png_cache[key] = out
        return out

    def image_put(self, q, raw):
        path = q["path"].upper()
        mod = q["mod"]
        entry = q["entry"]
        rp = rawpages.page_for(path, entry)
        if rp is not None:
            return rawpages.import_png(self.ws, mod, rp, raw, q.get("newpal") == "1")
        base = self.ws.read_effective(mod, path)
        newpal = q.get("newpal") == "1"
        if entry.startswith("tim:"):
            new = tim.from_png(base, raw, int(entry[4:]), new_palette=newpal)
        else:
            new = images.import_png(base, entry, raw, newpal)
        changed = self.ws.write_mod_file(mod, path, new)
        return {"changed": changed, "size": len(new), "original_size": len(self.ws.read_original(path))}

    def image_revert(self, q, body):
        """Volta uma imagem ao original sem mexer nas outras do mesmo arquivo."""
        path = q["path"].upper()
        mod = q["mod"]
        entry = q["entry"]
        rp = rawpages.page_for(path, entry)
        if rp is not None:
            rawpages.revert(self.ws, mod, rp)
            return {"ok": True}
        orig = self.ws.read_original(path)
        base = self.ws.read_effective(mod, path)
        if entry.startswith("tim:"):
            o = int(entry[4:])
            t = tim.parse(orig, o)
            new = base[:o] + orig[o:o + t.raw_len] + base[o + t.raw_len:]
        else:
            new = container.replace(base, entry, container.get(orig, entry))
        self.ws.write_mod_file(mod, path, new)
        return {"ok": True}

    # ---- times ---------------------------------------------------------
    def teams_get(self, q, body):
        return teams.squads(self.ws, q.get("mod"))

    def teams_save(self, q, body):
        return teams.save_names(self.ws, q["mod"], body["names"])

    # ---- uniformes -------------------------------------------------------
    def kits_get(self, q, body):
        return {"teams": kits.kits(self.ws, q.get("mod")), "designs": kits.designs(self.ws, q.get("mod"))}

    def kits_sprites(self, q, body):
        return kits.sprite_data(self.ws)

    def kits_save(self, q, body):
        return kits.save_kit(self.ws, q["mod"], int(body["team"]), int(body["tipo"]), body["colors"],
                             body.get("design"))

    def kits_revert(self, q, body):
        return kits.revert_kit(self.ws, q["mod"], int(body["team"]), int(body["tipo"]))

    # ---- HUD personalizado ----------------------------------------------
    def hud_get(self, q, body):
        return hud.state(self.ws)

    def hud_save(self, q, body):
        return hud.save_layout(self.ws, body["layout"])

    def hud_delete(self, q, body):
        return hud.delete_layout(self.ws)

    def hud_put(self, q, raw):
        return hud.put_file(self.ws, q["path"], raw)

    # ---- times novos (mod iss.times-novos) --------------------------------
    def novos_get(self, q, body):
        return novos_times.state(self.ws)

    def novos_create(self, q, body):
        return novos_times.create_team(self.ws, body.get("nome", ""), int(body.get("base", 0)))

    def novos_save(self, q, body):
        return novos_times.save_team(self.ws, body["team"])

    def novos_delete(self, q, body):
        return novos_times.delete_team(self.ws, body["id"])

    def novos_image_put(self, q, raw):
        return novos_times.put_image(self.ws, q["id"], q["tipo"], raw)

    def novos_image_delete(self, q, body):
        return novos_times.delete_image(self.ws, body["id"], body["tipo"])

    def novos_build(self, q, body):
        r = novos_times.build_pack(self.ws)
        self._enable_times()
        return r

    # ---- aba Times (seleções editadas + times criados) ---------------------
    def times_get(self, q, body):
        st = novos_times.times_state(self.ws)
        st["plugin_ligado"] = self._times_enabled()
        return st

    def times_team(self, q, body):
        if q.get("id"):
            return novos_times.team_full(self.ws, tid=q["id"])
        return novos_times.team_full(self.ws, sel=int(q["sel"]))

    def times_save(self, q, body):
        t = novos_times.save_team(self.ws, body["team"])
        return novos_times.team_full(self.ws, tid=t["id"])

    def times_restore(self, q, body):
        """Apaga a edição de uma seleção: ela volta a ser a original."""
        sel = int(body["sel"])
        novos_times.delete_team(self.ws, novos_times.selection_id(sel))
        return novos_times.team_full(self.ws, sel=sel)

    def _times_enabled(self) -> bool:
        import tomllib
        gd = (self.ws.config.get("game_dir") or "").strip()
        p = os.path.join(gd, "mods", "state.toml")
        if not gd or not os.path.isfile(p):
            return False
        with open(p, "rb") as f:
            st = tomllib.load(f)
        return any(x.get("package_id") == TIMES_PKG and x.get("id") == TIMES_FEATURE and x.get("enabled")
                   for x in st.get("feature", []))

    def _enable_times(self):
        gd = (self.ws.config.get("game_dir") or "").strip()
        if gd and os.path.isdir(os.path.join(gd, "mods")):
            builder.set_feature(gd, TIMES_PKG, TIMES_FEATURE, True, TIMES_VER)

    def apply_all(self, q, body):
        """Botão "Aplicar no jogo": envia os times e constrói o mod atual."""
        out = {"times": None, "mod": None}
        if novos_times.list_teams(self.ws):
            out["times"] = novos_times.build_pack(self.ws)
            self._enable_times()
        mod = q.get("mod")
        if mod:
            from .workspace import iter_mod_files
            if any(True for _ in iter_mod_files(self.ws.mod_dir(mod))):
                out["mod"] = builder.build(self.ws, mod, install=True, enable=True).to_json()
        return out


ROUTES = {
    ("GET", "/api/state"): "state",
    ("POST", "/api/config"): "config",
    ("POST", "/api/extract"): "extract",
    ("POST", "/api/mods"): "mod_create",
    ("POST", "/api/mod/meta"): "mod_meta",
    ("POST", "/api/mod/build"): "mod_build",
    ("POST", "/api/mod/enable"): "mod_enable",
    ("GET", "/api/files"): "files",
    ("POST", "/api/file/revert"): "file_revert",
    ("GET", "/api/texts"): "texts_get",
    ("POST", "/api/texts"): "texts_save",
    ("GET", "/api/audio/banks"): "audio_banks",
    ("GET", "/api/audio/clips"): "audio_clips",
    ("POST", "/api/audio/rate"): "audio_rate",
    ("POST", "/api/audio/transcript"): "audio_transcript",
    ("POST", "/api/audio/auto"): "audio_auto",
    ("POST", "/api/audio/restore"): "audio_restore",
    ("GET", "/api/image/files"): "image_files",
    ("GET", "/api/image/list"): "image_list",
    ("POST", "/api/image/revert"): "image_revert",
    ("GET", "/api/stadiums"): "stadiums",
    ("POST", "/api/stadiums/nome"): "stadium_name",
    ("GET", "/api/stadiums/extras"): "stadium_extras",
    ("GET", "/api/redes"): "redes_get",
    ("POST", "/api/redes"): "redes_apply",
    ("GET", "/api/image/all"): "image_all",
    ("GET", "/api/times"): "times_get",
    ("GET", "/api/times/time"): "times_team",
    ("POST", "/api/times/salvar"): "times_save",
    ("POST", "/api/times/restaurar"): "times_restore",
    ("POST", "/api/aplicar"): "apply_all",
    ("GET", "/api/teams"): "teams_get",
    ("POST", "/api/teams"): "teams_save",
    ("GET", "/api/kits"): "kits_get",
    ("GET", "/api/kits/sprites"): "kits_sprites",
    ("POST", "/api/kits"): "kits_save",
    ("POST", "/api/kits/revert"): "kits_revert",
    ("GET", "/api/hud"): "hud_get",
    ("POST", "/api/hud"): "hud_save",
    ("POST", "/api/hud/delete"): "hud_delete",
    ("GET", "/api/novos"): "novos_get",
    ("POST", "/api/novos/criar"): "novos_create",
    ("POST", "/api/novos/salvar"): "novos_save",
    ("POST", "/api/novos/apagar"): "novos_delete",
    ("POST", "/api/novos/imagem/apagar"): "novos_image_delete",
    ("POST", "/api/novos/enviar"): "novos_build",
}
RAW_ROUTES = {  # corpo binário
    ("PUT", "/api/file"): "file_put",
    ("PUT", "/api/audio/replace"): "audio_replace",
    ("PUT", "/api/image"): "image_put",
    ("PUT", "/api/hud/file"): "hud_put",
    ("PUT", "/api/novos/imagem"): "novos_image_put",
}


def make_handler(api: Api):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, code, body: bytes, ctype="application/json; charset=utf-8", extra=None):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def _json(self, obj, code=200):
            self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"))

        def _handle(self, method):
            u = urlparse(self.path)
            q = {k: v[0] for k, v in parse_qs(u.query).items()}
            n = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(n) if n else b""
            try:
                if (method, u.path) in ROUTES:
                    body = json.loads(raw or b"{}")
                    return self._json(getattr(api, ROUTES[(method, u.path)])(q, body))
                if (method, u.path) in RAW_ROUTES:
                    return self._json(getattr(api, RAW_ROUTES[(method, u.path)])(q, raw))
                if method == "GET" and u.path == "/api/file":
                    data = api.ws.read_effective(q.get("mod"), q["path"].upper())
                    name = q["path"].split("/")[-1]
                    return self._send(200, data, "application/octet-stream",
                                      {"Content-Disposition": f'attachment; filename="{name}"'})
                if method == "GET" and u.path == "/api/audio/wav":
                    mod = None if q.get("orig") == "1" else q.get("mod")
                    return self._send(200, audio.clip_wav(api.ws, q["path"], int(q["index"]), mod), "audio/wav")
                if method == "GET" and u.path == "/api/hud/file":
                    data = hud.get_file(api.ws, q["path"])
                    ctype = "image/png" if q["path"].lower().endswith(".png") else "application/json"
                    return self._send(200, data, ctype)
                if method == "GET" and u.path == "/api/novos/previa.png":
                    return self._send(200, novos_times.preview(api.ws, q["id"], q["tipo"]), "image/png")
                if method == "GET" and u.path == "/api/times/img.png":
                    sel = q.get("sel")
                    return self._send(200, novos_times.image_png(
                        api.ws, q["tipo"], tid=q.get("id") or None,
                        sel=int(sel) if sel not in (None, "") else None,
                        scale=int(q.get("escala") or 0)), "image/png")
                if method == "GET" and u.path == "/api/novos/original.png":
                    return self._send(200, novos_times.original_flag_png(api.ws, int(q["team"])), "image/png")
                if method == "GET" and u.path == "/api/redes/previa.png":
                    return self._send(200, api.redes_preview(q), "image/png")
                if method == "GET" and u.path == "/api/image.png":
                    return self._send(200, api.image_png(q), "image/png")
                if method == "GET":
                    rel = "index.html" if u.path in ("/", "") else u.path.lstrip("/")
                    p = os.path.normpath(os.path.join(WEB, rel))
                    if p.startswith(WEB) and os.path.isfile(p):
                        with open(p, "rb") as f:
                            ctype = mimetypes.guess_type(p)[0] or "application/octet-stream"
                            if ctype.startswith("text/") or ctype.endswith("javascript"):
                                ctype += "; charset=utf-8"
                            return self._send(200, f.read(), ctype)
                self._json({"error": "não encontrado"}, 404)
            except Exception as e:  # erro vira mensagem na interface
                traceback.print_exc()
                self._json({"error": str(e) or e.__class__.__name__}, 400)

        def do_GET(self):
            self._handle("GET")

        def do_POST(self):
            self._handle("POST")

        def do_PUT(self):
            self._handle("PUT")

    return H


def serve(ws: Workspace, port: int = 8765, open_browser: bool = True):
    api = Api(ws)
    httpd = ThreadingHTTPServer(("127.0.0.1", port), make_handler(api))
    url = f"http://127.0.0.1:{port}/"
    print(f"ISS ModKit rodando em {url}  (Ctrl+C para sair)")
    print(f"Dados do ModKit: {ws.root}")
    if open_browser:
        threading.Timer(0.5, lambda: webbrowser.open(url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
