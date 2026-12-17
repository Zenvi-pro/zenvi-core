"""
 @file
 @brief A file's saved index, loaded from the shelf and joined by time into one record per shot.

 Every layer keeps its own boundaries on a shared per-file timeline in seconds; here they are
 joined by shot: structure (cuts, camera motion), watch (what happens), look (colour), speech
 (what is said) and the search vectors. Loading is cached (float32 vector matrices, bounded by rows), so
 searching a project is a handful of matrix products, not disk reads.
"""

from __future__ import annotations

import threading
from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

import numpy as np

from classes.media_index import quality, schema as S, vectors
from classes.media_index.store import Shelf
from classes.system_memory import vector_cache_max_rows

MAX_CACHED_ROWS = 250_000      # upper ceiling on >=64 GB workstations
_lock = threading.Lock()
_cache: "OrderedDict[tuple, FileIndex]" = OrderedDict()


def _max_cached_rows() -> int:
    return min(MAX_CACHED_ROWS, vector_cache_max_rows())


@dataclass
class FileIndex:
    sha: str
    file_id: str = ""
    name: str = ""
    path: str = ""
    media_type: str = "video"
    duration: float = 0.0
    orientation: str = ""
    captured_at: str = ""
    gps: Optional[Dict[str, float]] = None
    camera: Dict[str, str] = field(default_factory=dict)
    technical: Dict[str, Any] = field(default_factory=dict)
    shots: List[Dict[str, Any]] = field(default_factory=list)
    sentences: List[Dict[str, Any]] = field(default_factory=list)
    speech_language: str = ""
    speech_words: int = 0
    speech_retried: str = ""          # the language it was re-transcribed in when the first pass found next to nothing
    audio: Dict[str, Any] = field(default_factory=dict)
    look_file: Dict[str, Any] = field(default_factory=dict)
    pipeline: Dict[str, Any] = field(default_factory=dict)
    warnings: List[str] = field(default_factory=list)
    text_rows: List[Dict[str, Any]] = field(default_factory=list)      # spoken sentences and shot descriptions
    text_matrix: Optional[np.ndarray] = None
    image_rows: List[Dict[str, Any]] = field(default_factory=list)
    image_matrix: Optional[np.ndarray] = None
    audio_rows: List[Dict[str, Any]] = field(default_factory=list)
    audio_matrix: Optional[np.ndarray] = None
    vector_model: str = ""                                             # the model all of this file's vectors come from
    layers: Dict[str, bool] = field(default_factory=dict)
    not_applicable: List[str] = field(default_factory=list)
    scenes: List[Dict[str, Any]] = field(default_factory=list)
    music_desc: List[Dict[str, Any]] = field(default_factory=list)       # lazy cloud reading of a music file (inferred)

    @property
    def rows(self) -> int:
        return len(self.text_rows) + len(self.image_rows) + len(self.audio_rows)

    def shot_at(self, t: float) -> Optional[Dict[str, Any]]:
        for s in self.shots:
            if s["start"] <= t < s["end"]:
                return s
        return self.shots[-1] if self.shots and t >= self.shots[-1]["end"] - 1e-6 else None

    def shots_between(self, start: float, end: float) -> List[Dict[str, Any]]:
        return [s for s in self.shots if s["end"] > start and s["start"] < end]


def load_file_index(shelf: Shelf, sha: str, *, file_id: str = "", name: str = "", path: str = "",
                    media_type: str = "video") -> Optional[FileIndex]:
    """The joined index for one file, or None when nothing of it is on the shelf."""
    manifest = shelf.manifest(sha)
    if not manifest.get("layers"):
        return None
    ready = {layer: shelf.layer_ready(sha, layer) for layer in S.LAYER_VERSIONS}      # older versions still read (additive shapes)
    source = manifest.get("source") or {}
    fi = FileIndex(sha=sha, file_id=file_id, name=name, path=path, media_type=source.get("media_type") or media_type,
                   duration=float(source.get("duration") or 0.0), orientation=str(source.get("orientation") or ""),
                   captured_at=str(source.get("captured_at") or ""), gps=source.get("gps") or None,
                   camera=dict(source.get("camera") or {}), technical=dict(source.get("technical") or {}),
                   layers=ready, not_applicable=[name for name in S.LAYER_VERSIONS if (shelf.layer(sha, name) or {}).get("status") == S.NOT_APPLICABLE])
    structure = shelf.read_json(sha, "structure.json") if ready[S.LAYER_STRUCTURE] else None
    look = shelf.read_json(sha, "look.json") if ready[S.LAYER_LOOK] else None
    watch = shelf.read_json(sha, "watch.json") if ready[S.LAYER_WATCH] else None
    speech = shelf.read_json(sha, "speech.json") if ready[S.LAYER_SPEECH] else None
    if ready[S.LAYER_AUDIO]:
        fi.audio = shelf.read_json(sha, "audio.json") or {}
    if look:
        fi.look_file = (look.get("file") or {})
        fi.pipeline = look.get("pipeline") or {}
        fi.warnings = list(look.get("warnings") or [])
    look_by_id = {s["id"]: s for s in (look or {}).get("shots") or []}
    watch_by_id = {s["id"]: s for s in (watch or {}).get("shots") or []}
    per_shot = (speech or {}).get("per_shot") or {}
    for shot in (structure or {}).get("shots") or []:
        sid = int(shot["id"])
        lk = look_by_id.get(sid) or {}
        fi.shots.append({
            "id": sid, "start": float(shot["start"]), "end": float(shot["end"]),
            "duration": float(shot.get("duration") or (shot["end"] - shot["start"])),
            "opens_with": shot.get("opens_with"), "black": bool(shot.get("black")),
            "motion": shot.get("motion") or {}, "sharpness": shot.get("sharpness"), "watch": watch_by_id.get(sid),
            "look": lk.get("profile"), "look_extras": lk.get("extras"),
            "speech": per_shot.get(str(sid)),
        })
    fi.sentences = list((speech or {}).get("sentences") or [])
    fi.speech_language = str((speech or {}).get("language") or "")
    fi.speech_words = len((speech or {}).get("words") or [])
    fi.speech_retried = str((speech or {}).get("retried_language") or "")
    sharps = [s["sharpness"] for s in fi.shots if s.get("sharpness") is not None]
    median = float(np.median(sharps)) if sharps else None
    windows = fi.audio.get("windows") or []
    for shot in fi.shots:
        trouble = quality.audio_trouble(windows, shot["start"], shot["end"], fi.audio.get("noise_floor_db")) if windows else None
        shot["quality"] = quality.shot_quality(shot, median_sharpness=median, audio=trouble, watch=shot.get("watch"))
    if ready[S.LAYER_VECTORS]:
        rows, matrix, fi.vector_model = vectors.read_layer(shelf, sha)
        for kinds, name in ((("speech", "shot"), "text"), (("image",), "image"), (("audio",), "audio")):
            idx = [i for i, r in enumerate(rows) if r.get("kind") in kinds]
            if idx and matrix is not None:
                setattr(fi, name + "_rows", [rows[i] for i in idx])
                # Store as float16 in cache (50% less RAM; numpy @ promotes with float32 queries).
                setattr(fi, name + "_matrix", np.asarray(matrix[idx], dtype=np.float16))
    fi.scenes = quality.scenes_of(fi)
    if shelf.layer_ready(sha, S.LAYER_MUSIC_DESC):
        fi.music_desc = list((shelf.read_json(sha, "music_desc.json") or {}).get("windows") or [])
    return fi


def get_file_index(shelf: Shelf, sha: str, **kw: Any) -> Optional[FileIndex]:
    """Cached ``load_file_index``; the cache is invalidated when the shelf's manifest changes."""
    try:
        manifest = shelf.manifest(sha)
        stamp = (max([float(r.get("updated") or 0) for r in manifest.get("layers", {}).values()] or [0.0]),
                 repr(sorted((manifest.get("source") or {}).items(), key=lambda kv: kv[0])))      # layers or source facts changed
    except Exception:
        stamp = (0.0, "")
    key = (shelf.root, sha, stamp)
    with _lock:
        hit = _cache.get(key)
        if hit is not None:
            _cache.move_to_end(key)
            return _with_identity(hit, kw)
    fi = load_file_index(shelf, sha, **kw)
    if fi is None:
        return None
    with _lock:
        for old in [k for k in _cache if k[:2] == key[:2]]:
            _cache.pop(old, None)
        _cache[key] = fi
        total = sum(v.rows for v in _cache.values())
        row_limit = _max_cached_rows()
        while total > row_limit and len(_cache) > 1:
            _, evicted = _cache.popitem(last=False)
            total -= evicted.rows
    return fi


def _with_identity(fi: FileIndex, kw: Dict[str, Any]) -> FileIndex:
    """The cached index re-labelled for this project's file (same content, different file id)."""
    if all(getattr(fi, k, None) == v for k, v in kw.items() if v):
        return fi
    clone = FileIndex(**{**fi.__dict__})
    for k, v in kw.items():
        if v:
            setattr(clone, k, v)
    return clone


def clear_cache() -> None:
    with _lock:
        _cache.clear()
