"""
 @file
 @brief The two small ONNX models behind people identity: where they live, how they are fetched, and how they are loaded.

 Faces are found with YuNet (MIT, 0.2 MB) and recognised with SFace (Apache 2.0, 37 MB), both from the OpenCV model zoo; voices are
 told apart with WeSpeaker's ResNet34 (CC-BY-4.0, 27 MB: needs attribution). They run locally through onnxruntime, which is the optional speech extra (``requirements-speech.txt``). Nothing is fetched unless the
 user turned the people preference on and asked for it, every file is checked against a pinned SHA-256, and a download is
 staged in a temporary file and only then moved into place.
"""

from __future__ import annotations

import os
import threading
from typing import Any, Callable, Dict, Optional

from classes.verified_download import DownloadError, fetch_verified, is_intact

_ZOO = "https://github.com/opencv/opencv_zoo/raw/main/models"
MODELS: Dict[str, Dict[str, Any]] = {
    "detector": {"file": "face_detection_yunet_2023mar.onnx", "url": f"{_ZOO}/face_detection_yunet/face_detection_yunet_2023mar.onnx",
                 "sha256": "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4", "bytes": 232589, "license": "MIT"},
    "recognizer": {"file": "face_recognition_sface_2021dec.onnx", "url": f"{_ZOO}/face_recognition_sface/face_recognition_sface_2021dec.onnx",
                   "sha256": "0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79", "bytes": 38696353, "license": "Apache-2.0"},
    "voice": {"file": "voxceleb_resnet34_LM.onnx", "url": "https://huggingface.co/Wespeaker/wespeaker-voxceleb-resnet34-LM/resolve/main/voxceleb_resnet34_LM.onnx",
              "sha256": "7bb2f06e9df17cdf1ef14ee8a15ab08ed28e8d0ef5054ee135741560df2ec068", "bytes": 26530309, "license": "CC-BY-4.0",
              "attribution": "WeSpeaker ResNet34 speaker model (Wespeaker project, trained on VoxCeleb2), CC BY 4.0"},
}
FACE_MODELS = ("detector", "recognizer")


class PeopleUnavailable(RuntimeError):
    """People identity cannot run, and why (a missing package or model)."""


def models_dir() -> str:
    try:
        from classes import info
        base = getattr(info, "USER_PATH", None) or os.path.join(os.path.expanduser("~"), ".openshot_qt")
    except Exception:
        base = os.path.join(os.path.expanduser("~"), ".openshot_qt")
    return os.path.join(base, "models", "people")


def model_path(name: str) -> Optional[str]:
    """The installed model's path when it is there and intact, else None."""
    spec = MODELS[name]
    path = os.path.join(models_dir(), spec["file"])
    return path if is_intact(path, spec["sha256"], spec["bytes"]) else None


def runtime_available() -> bool:
    try:
        import onnxruntime  # noqa: F401
        return True
    except Exception:
        return False


def status() -> Dict[str, Any]:
    """What is installed: the runtime and each model."""
    return {"runtime": runtime_available(), "models": {n: bool(model_path(n)) for n in MODELS},
            "faces_ready": all(model_path(n) for n in FACE_MODELS), "voices_ready": bool(model_path("voice")),
            "download_bytes": sum(s["bytes"] for n, s in MODELS.items() if not model_path(n)),
            "licenses": {n: s["license"] for n, s in MODELS.items()},
            "attributions": [s["attribution"] for s in MODELS.values() if s.get("attribution")]}


def download(progress: Optional[Callable[[float], None]] = None, should_cancel: Optional[Callable[[], bool]] = None,
             fetch: Optional[Callable[[str], Any]] = None) -> Dict[str, Any]:
    """Fetch every model that is missing. Each is checked against its pinned hash and moved into place only when whole.

    Blocks on the network: call it from a worker, never the GUI thread. ``fetch`` (url -> readable) exists for tests.
    Returns ``{"ok", "installed", "error"}``; a failed or cancelled download leaves nothing half-written.
    """
    os.makedirs(models_dir(), exist_ok=True)
    todo = [n for n in MODELS if not model_path(n)]
    total = sum(MODELS[n]["bytes"] for n in todo) or 1
    before = 0
    installed = []
    for name in todo:
        spec = MODELS[name]
        base = before

        def report(read: int, base: int = base) -> None:
            if progress:
                progress(min(1.0, (base + read) / total))

        try:
            fetch_verified(spec["url"], os.path.join(models_dir(), spec["file"]), sha256=spec["sha256"], size=spec["bytes"],
                           progress=report, should_cancel=should_cancel, opener=fetch)
        except DownloadError as exc:
            if exc.cancelled:
                return {"ok": False, "installed": installed, "error": "cancelled"}
            if "checksum" in str(exc):
                return {"ok": False, "installed": installed, "error": f"the {name} model did not match its checksum; nothing was installed"}
            return {"ok": False, "installed": installed, "error": f"could not download the {name} model: {exc}"[:200]}
        before += spec["bytes"]
        installed.append(name)
    return {"ok": True, "installed": installed, "error": None}


def remove_models() -> int:
    """Delete the downloaded models. Returns how many files were removed."""
    count = 0
    for spec in MODELS.values():
        try:
            os.remove(os.path.join(models_dir(), spec["file"]))
            count += 1
        except OSError:
            pass
    return count


IDLE_SECONDS = 60.0
_sessions: Dict[str, Any] = {}
_lock = threading.Lock()
_idle_timer: Optional[threading.Timer] = None


def _reset_idle_timer_locked() -> None:
    global _idle_timer
    if _idle_timer is not None:
        _idle_timer.cancel()
        _idle_timer = None
    if IDLE_SECONDS > 0:
        timer = threading.Timer(IDLE_SECONDS, clear_sessions)
        timer.daemon = True
        timer.start()
        _idle_timer = timer


def session(name: str) -> Any:
    """The loaded onnxruntime session for a model (cached with idle eviction)."""
    with _lock:
        if name in _sessions:
            _reset_idle_timer_locked()
            return _sessions[name]
        if not runtime_available():
            raise PeopleUnavailable("people identity needs the onnxruntime package (pip install -r requirements-speech.txt)")
        path = model_path(name)
        if not path:
            raise PeopleUnavailable(f"the {name} model is not installed: run the people setup to download it ({MODELS[name]['bytes'] // 1000} KB)")
        import onnxruntime as ort
        opts = ort.SessionOptions()
        opts.log_severity_level = 3
        opts.intra_op_num_threads = 2
        _sessions[name] = ort.InferenceSession(path, opts, providers=["CPUExecutionProvider"])
        _reset_idle_timer_locked()
        return _sessions[name]


def clear_sessions() -> None:
    global _idle_timer
    with _lock:
        if _idle_timer is not None:
            _idle_timer.cancel()
            _idle_timer = None
        _sessions.clear()
