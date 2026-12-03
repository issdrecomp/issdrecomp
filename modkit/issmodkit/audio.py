"""Catálogo dos áudios de voz do ISS Deluxe, transcrições e substituição de clipes.

Bancos SPU-ADPCM (um arquivo, vários clipes separados pela flag de fim):
  SOUND/VO049.BIN          narração (≈1160 clipes)
  SOUND/COUNTRY0|1/*.BIN   nome de cada seleção dito pelo narrador (2 variantes)
  SOUND/WAVE*.BIN          efeitos/instrumentos

Um clipe novo é gravado no mesmo lugar do original: as posições ficam iguais,
porque o jogo localiza cada clipe pela posição dentro do arquivo. Por isso o
áudio substituto não pode ser mais longo que o original (o excedente é cortado e
o editor avisa). Clipe mais curto: o resto do espaço vira silêncio.

As músicas (SOUND/BGM/*.PCM) usam outro layout (estéreo) e ainda estão em análise.
"""
from __future__ import annotations

import json
import os
import threading

from . import adpcm
from .workspace import Workspace

DEFAULT_RATE = 22050  # estimada pela F0 da voz; ajustável por banco no editor

BANK_GROUPS = [
    ("Narração", lambda p: p == "SOUND/VO049.BIN"),
    ("Nomes das seleções", lambda p: p.startswith("SOUND/COUNTRY")),
    ("Efeitos", lambda p: p.startswith("SOUND/WAVE") and p.endswith(".BIN")),
]

_clip_cache: dict[str, list] = {}
_lock = threading.Lock()


def banks(ws: Workspace) -> list[dict]:
    out = []
    for path, df in sorted(ws.files().items()):
        for group, test in BANK_GROUPS:
            if test(path) and df.size >= 256:
                out.append({"path": path, "group": group, "size": df.size})
    return out


def original_clips(ws: Workspace, path: str) -> list[tuple[int, int]]:
    with _lock:
        if path not in _clip_cache:
            _clip_cache[path] = adpcm.clips(ws.read_original(path))
        return _clip_cache[path]


def rates(ws: Workspace) -> dict:
    return ws.config.get("audio_rates", {})


def rate_for(ws: Workspace, path: str) -> int:
    r = rates(ws)
    return int(r.get(path) or r.get(path.split("/")[1] if "/" in path else path) or DEFAULT_RATE)


# ---- transcrições -----------------------------------------------------------
def _tr_path(ws: Workspace):
    return os.path.join(ws.root, "transcricoes.json")


def transcripts(ws: Workspace) -> dict:
    p = _tr_path(ws)
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_transcript(ws: Workspace, key: str, value: dict):
    with _lock:
        t = transcripts(ws)
        t[key] = value
        p = _tr_path(ws)
        with open(p + ".tmp", "w", encoding="utf-8") as f:
            json.dump(t, f, indent=1, ensure_ascii=False)
        os.replace(p + ".tmp", p)


def clip_list(ws: Workspace, path: str, mod: str | None) -> list[dict]:
    rate = rate_for(ws, path)
    tr = transcripts(ws)
    replaced = set((ws.editor_json(mod, "audio.json", {}) or {}).get(path, {}).keys()) if mod else set()
    out = []
    for i, (a, b) in enumerate(original_clips(ws, path)):
        samples = (b - a) // 16 * 28
        key = f"{path}#{i}"
        t = tr.get(key, {})
        out.append({
            "index": i, "offset": a, "bytes": b - a,
            "duration": round(samples / rate, 3),
            "text": t.get("text", ""), "segments": t.get("segments", []),
            "auto": t.get("auto", False),
            "replaced": str(i) in replaced,
        })
    return out


def clip_wav(ws: Workspace, path: str, index: int, mod: str | None = None) -> bytes:
    a, b = original_clips(ws, path)[index]
    data = ws.read_effective(mod, path)
    return adpcm.wav_bytes(adpcm.decode(data, a, b), rate_for(ws, path))


def replace_clip(ws: Workspace, mod: str, path: str, index: int, wav: bytes) -> dict:
    """Codifica o WAV e grava no lugar do clipe, dentro do arquivo do mod."""
    a, b = original_clips(ws, path)[index]
    rate = rate_for(ws, path)
    pcm = adpcm.read_wav(wav, rate)
    max_samples = (b - a) // 16 * 28
    cut = max(0, len(pcm) - max_samples)
    pcm = pcm[:max_samples]
    enc = adpcm.encode(pcm)
    slot = b - a
    if len(enc) > slot:
        enc = enc[:slot]
        enc = enc[:-16] + bytes([enc[-16], enc[-15] | 1]) + enc[-14:]
    enc = enc + bytes(slot - len(enc))  # silêncio após a flag de fim
    data = bytearray(ws.read_effective(mod, path))
    data[a:b] = enc
    ws.write_mod_file(mod, path, bytes(data))
    meta = ws.editor_json(mod, "audio.json", {}) or {}
    meta.setdefault(path, {})[str(index)] = {"seconds": round(len(pcm) / rate, 3), "cut_seconds": round(cut / rate, 3)}
    ws.save_editor_json(mod, "audio.json", meta)
    return {"seconds": round(len(pcm) / rate, 3), "cut_seconds": round(cut / rate, 3),
            "max_seconds": round(max_samples / rate, 3)}


def restore_clip(ws: Workspace, mod: str, path: str, index: int):
    a, b = original_clips(ws, path)[index]
    data = bytearray(ws.read_effective(mod, path))
    data[a:b] = ws.read_original(path)[a:b]
    ws.write_mod_file(mod, path, bytes(data))
    meta = ws.editor_json(mod, "audio.json", {}) or {}
    meta.get(path, {}).pop(str(index), None)
    ws.save_editor_json(mod, "audio.json", meta)


# ---- transcrição automática (opcional) ---------------------------------------
_model = None


def whisper_available() -> bool:
    try:
        import faster_whisper  # noqa: F401
        return True
    except ImportError:
        return False


def auto_transcribe(ws: Workspace, path: str, index: int, language: str = "en") -> dict:
    """Usa faster-whisper (local, offline depois de baixar o modelo) se estiver instalado."""
    global _model
    import tempfile
    from faster_whisper import WhisperModel
    if _model is None:
        _model = WhisperModel(ws.config.get("whisper_model", "small"), device="auto", compute_type="int8")
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
        f.write(clip_wav(ws, path, index))
        tmp = f.name
    try:
        segs, _ = _model.transcribe(tmp, language=language, word_timestamps=False)
        segments = [{"start": round(s.start, 2), "end": round(s.end, 2), "text": s.text.strip()} for s in segs]
    finally:
        os.remove(tmp)
    value = {"text": " ".join(s["text"] for s in segments).strip(), "segments": segments, "auto": True}
    save_transcript(ws, f"{path}#{index}", value)
    return value
