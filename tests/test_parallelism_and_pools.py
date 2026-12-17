"""Tests for media indexing parallelism, probe memoization, LIFO thumbnails, and bounded pools."""

from __future__ import annotations

import json
import threading
import time
from types import SimpleNamespace


def test_probe_media_memoizes_unchanged_file_and_invalidates_on_change(monkeypatch, tmp_path):
    from classes.media_index import probe as probe_mod

    probe_mod.clear_probe_cache()
    media = tmp_path / "clip.mp4"
    media.write_bytes(b"abc123")

    calls = []
    fake_json = json.dumps({
        "format": {"duration": "5.0"},
        "streams": [{"codec_type": "video", "width": 1920, "height": 1080, "r_frame_rate": "30/1"}],
    })

    def fake_run_ffmpeg(cmd, **kw):
        calls.append(cmd)
        return SimpleNamespace(returncode=0, stdout=fake_json, stderr="")

    monkeypatch.setattr(probe_mod, "run_ffmpeg", fake_run_ffmpeg)

    r1 = probe_mod.probe_media(str(media))
    r2 = probe_mod.probe_media(str(media))
    assert r1["ok"] is True and r2["ok"] is True
    assert len(calls) == 1, "unchanged file should hit probe cache"

    # Mutating returned dict must not corrupt cache
    r1["duration"] = 999.0
    assert probe_mod.probe_media(str(media))["duration"] == 5.0

    # Changing file size/mtime invalidates cache
    media.write_bytes(b"abc123456789")
    probe_mod.probe_media(str(media))
    assert len(calls) == 2


def test_run_local_facts_runs_structure_and_audio_in_parallel(monkeypatch, tmp_path):
    from classes.media_index import audio as audio_mod
    from classes.media_index import facts as facts_mod
    from classes.media_index import probe as probe_mod
    from classes.media_index import structure as structure_mod
    from classes.media_index.store import Shelf

    media = tmp_path / "sample.mp4"
    media.write_bytes(b"fake")
    shelf = Shelf(str(tmp_path / "shelf"))
    sha = "a" * 64

    monkeypatch.setattr(
        facts_mod,
        "probe_media",
        lambda p: {
            "ok": True,
            "has_video": True,
            "has_audio": True,
            "duration": 10.0,
            "video": {"width": 1920, "height": 1080, "fps": 30.0, "orientation": "landscape"},
            "audio": {"codec": "aac", "sample_rate": 48000, "channels": 2},
        },
    )

    barrier = threading.Barrier(2, timeout=2.0)

    def fake_structure(path, probe, look=None, should_cancel=None, on_progress=None):
        barrier.wait()
        return {"shots": [{"id": 0, "start": 0.0, "end": 10.0, "duration": 10.0}]}

    def fake_audio(path, probe, should_cancel=None, on_progress=None):
        barrier.wait()
        return {"windows": []}

    monkeypatch.setattr(structure_mod, "analyze_structure", fake_structure)
    monkeypatch.setattr(audio_mod, "analyze_audio", fake_audio)

    out = facts_mod.compute_facts(str(media), fingerprint=sha, shelf=shelf, run_speech=False)
    assert out["ok"] is True
    assert out["layers"]["structure"] == "ready"
    assert out["layers"]["audio"] == "ready"


def test_extract_keyframes_honors_should_cancel(monkeypatch, tmp_path):
    from classes.media_index import vectors as vec_mod

    started = []

    def fake_run(cmd, **kw):
        started.append(cmd)
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(vec_mod, "run_ffmpeg", fake_run)
    plan = [{"t": float(i)} for i in range(10)]
    out = vec_mod.extract_keyframes("clip.mp4", plan, (224, 224), str(tmp_path), should_cancel=lambda: True)
    assert started == []
    assert all(x is None for x in out)


def test_audio_windows_kills_ffmpeg_on_early_close(monkeypatch):
    from classes.media_index import vectors as vec_mod

    killed = []
    waited = []

    class FakeStdout:
        def read(self, n):
            # Return non-silent float32 samples (>10s chunk)
            import numpy as np
            return (np.ones(n // 4, dtype="<f4") * 0.5).tobytes()

        def close(self):
            pass

    class FakeProc:
        stdout = FakeStdout()

        def poll(self):
            return None if not killed else -9

        def kill(self):
            killed.append(1)

        def wait(self, timeout=None):
            waited.append(timeout)
            return -9

    monkeypatch.setattr(vec_mod, "popen_ffmpeg", lambda *a, **kw: FakeProc())
    gen = vec_mod.audio_windows("clip.mp4")
    next(gen)
    gen.close()
    assert killed == [1]
    assert len(waited) == 1


def test_waveform_get_audio_data_deduplicates_inflight_file(monkeypatch):
    from classes import waveform as wf_mod

    entered = threading.Event()
    release = threading.Event()
    runs = []

    def fake_worker(file_id, clip_list, transaction_id):
        runs.append((file_id, list(clip_list)))
        entered.set()
        release.wait(timeout=2.0)

    monkeypatch.setattr(wf_mod, "get_waveform_thread", fake_worker)

    wf_mod.get_audio_data({"F1": ["C1"]})
    assert entered.wait(timeout=2.0)
    # Second concurrent request for same file_id is deduplicated while first is in-flight
    wf_mod.get_audio_data({"F1": ["C1"]})
    release.set()
    # Wait for pool task to finish
    wf_mod._waveform_pool().submit(lambda: None).result(timeout=2.0)
    assert len(runs) == 1


def test_thumbnail_server_uses_bounded_executor():
    from classes.thumbnail import httpThumbnailServer

    assert hasattr(httpThumbnailServer, "_max_workers") or hasattr(httpThumbnailServer, "_pool")


def test_thumbnail_worker_drains_newest_requests_first_lifo(monkeypatch):
    import sys
    import qt_api

    class _FakeMeta:
        def methodOffset(self):
            return 0

        def methodCount(self):
            return 0

    if not hasattr(qt_api.QObject, "staticMetaObject"):
        monkeypatch.setattr(qt_api, "QObject", type("_QObj", (), {"staticMetaObject": _FakeMeta()}))
    sys.modules.pop("windows.views.timeline_backend.qwidget", None)
    sys.modules.pop("windows.views.timeline_backend.qwidget.base", None)
    sys.modules.pop("windows.views.timeline_backend.qwidget.thumbnails", None)
    from windows.views.timeline_backend.qwidget import thumbnails as th_mod

    order = []

    worker = th_mod._ThumbnailWorker.__new__(th_mod._ThumbnailWorker)
    from collections import deque
    worker._queue = deque([
        ("C1", "F1", 1, 1, False),
        ("C2", "F1", 2, 1, False),
        ("C3", "F1", 3, 1, False),
    ])
    worker._current_generation = 1
    worker._stopping = False
    worker._processing = False
    worker._drain_scheduled = False
    worker._attempts = 1
    worker.thumbnail_ready = SimpleNamespace(emit=lambda cid, frame, img, gen: order.append(cid))
    worker._schedule_drain = lambda: None

    orig_load = th_mod.load_thumbnail_image
    th_mod.load_thumbnail_image = lambda fid, frame, **kw: (SimpleNamespace(), "")
    try:
        worker._process_next()
    finally:
        th_mod.load_thumbnail_image = orig_load

    assert order == ["C3", "C2", "C1"]


def test_cloud_sync_fetch_thumbnails_runs_in_parallel():
    from classes import cloud_sync as cs_mod

    barrier = threading.Barrier(2, timeout=2.0)

    class FakeSession:
        def get(self, url, timeout=None):
            barrier.wait()
            return SimpleNamespace(status_code=200, content=b"imgbytes")

    projects = [
        {"id": "p1", "thumbnailUrl": "https://example.com/1.jpg"},
        {"id": "p2", "thumbnailUrl": "https://example.com/2.jpg"},
    ]
    out = cs_mod.fetch_thumbnails(FakeSession(), projects, cancel=cs_mod.CancelToken())
    assert out == {"p1": b"imgbytes", "p2": b"imgbytes"}
