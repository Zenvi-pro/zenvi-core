"""Tests for hardware-adaptive memory budgets, LocalModelCoordinator, and lazy UI/model cleanup."""

from __future__ import annotations

import threading
import time
from types import SimpleNamespace

import numpy as np
import pytest

MIB = 1024 ** 2
GIB = 1024 ** 3


def test_hardware_adaptive_budgets_scale_between_16gb_unified_and_high_end():
    from classes.system_memory import (
        adaptive_proxy_workers,
        heavy_model_slots,
        preview_cache_cap_bytes,
        vector_cache_max_rows,
    )

    # Heavy local-model concurrency scales with RAM and discrete GPU VRAM
    assert heavy_model_slots(ram=8 * GIB, vram=0) == 1
    assert heavy_model_slots(ram=16 * GIB, vram=0) == 1
    assert heavy_model_slots(ram=16 * GIB, vram=12 * GIB) == 2
    assert heavy_model_slots(ram=32 * GIB, vram=0) == 2

    # Preview cache stays lean on <=16 GB unified memory, scales up on dGPU / >16 GB
    assert preview_cache_cap_bytes(768 * MIB, ram=16 * GIB, vram=0) == 512 * MIB
    assert preview_cache_cap_bytes(768 * MIB, ram=8 * GIB, vram=0) == 512 * MIB
    assert preview_cache_cap_bytes(768 * MIB, ram=16 * GIB, vram=8 * GIB) == 768 * MIB
    assert preview_cache_cap_bytes(1024 * MIB, ram=32 * GIB, vram=0) == 1024 * MIB

    # Vector shelf cache row cap scales with RAM
    assert vector_cache_max_rows(ram=8 * GIB) <= 45_000
    assert vector_cache_max_rows(ram=16 * GIB) <= 85_000
    assert vector_cache_max_rows(ram=32 * GIB) > vector_cache_max_rows(ram=16 * GIB)
    assert vector_cache_max_rows(ram=64 * GIB) == 250_000

    # Auto-proxy worker cap avoids thrashing <=16 GB laptops, scales up on beefy machines
    assert adaptive_proxy_workers(2, ram=16 * GIB, cpus=8) == 1
    assert adaptive_proxy_workers(4, ram=8 * GIB, cpus=4) == 1
    assert adaptive_proxy_workers(2, ram=32 * GIB, cpus=16) == 2
    assert adaptive_proxy_workers(4, ram=64 * GIB, cpus=24) == 4


def test_local_model_coordinator_serializes_on_16gb_and_evicts_idle_models():
    from classes.local_model_coordinator import LocalModelCoordinator

    evicted = []
    coord = LocalModelCoordinator(slots=1)
    coord.register_evictor("light_model", lambda: evicted.append("light"))

    active = []
    max_concurrent = [0]
    lock = threading.Lock()

    def worker(name):
        with coord.lease(name):
            with lock:
                active.append(name)
                max_concurrent[0] = max(max_concurrent[0], len(active))
            time.sleep(0.05)
            with lock:
                active.remove(name)

    t1 = threading.Thread(target=worker, args=("lfm3",))
    t2 = threading.Thread(target=worker, args=("ming_tts",))
    t1.start()
    t2.start()
    t1.join()
    t2.join()

    assert max_concurrent[0] == 1
    assert len(evicted) >= 2


def test_local_model_coordinator_allows_parallel_models_on_high_end_system():
    from classes.local_model_coordinator import LocalModelCoordinator

    coord = LocalModelCoordinator(slots=2)
    barrier = threading.Barrier(2, timeout=2.0)
    entered = []

    def worker(name):
        with coord.lease(name):
            entered.append(name)
            barrier.wait()

    t1 = threading.Thread(target=worker, args=("m1",))
    t2 = threading.Thread(target=worker, args=("m2",))
    t1.start()
    t2.start()
    t1.join()
    t2.join()

    assert set(entered) == {"m1", "m2"}


def test_people_models_schedules_idle_eviction_and_clear_cancels_timer(monkeypatch):
    from classes.media_index import people_models as pm

    pm.clear_sessions()
    monkeypatch.setattr(pm, "IDLE_SECONDS", 0.05)
    monkeypatch.setattr(pm, "runtime_available", lambda: True)
    monkeypatch.setattr(pm, "model_path", lambda name: "/fake/model.onnx")

    fake_ort = SimpleNamespace(
        SessionOptions=lambda: SimpleNamespace(log_severity_level=0, intra_op_num_threads=1),
        InferenceSession=lambda path, opts, providers: SimpleNamespace(path=path),
    )
    monkeypatch.setitem(__import__("sys").modules, "onnxruntime", fake_ort)

    sess = pm.session("yunet")
    assert sess.path == "/fake/model.onnx"
    assert "yunet" in pm._sessions

    # Wait briefly for idle eviction timer to clear in-process ORT sessions
    deadline = time.monotonic() + 1.0
    while pm._sessions and time.monotonic() < deadline:
        time.sleep(0.02)
    assert pm._sessions == {}


def test_library_stores_fp16_vectors_and_respects_adaptive_row_budget(monkeypatch, tmp_path):
    from classes.media_index import library as lib_mod
    from classes.media_index import schema as S
    from classes.media_index import vectors as vec_mod
    from classes.media_index.store import Shelf

    lib_mod.clear_cache()
    monkeypatch.setattr(lib_mod, "_max_cached_rows", lambda: 15)

    shelf = Shelf(str(tmp_path / "shelf"))
    for idx in range(2):
        sha = f"{idx:064x}"
        shelf.write_json(sha, "structure.json", {"shots": [{"id": 0, "start": 0.0, "end": 5.0}]})
        shelf.set_layer(sha, S.LAYER_STRUCTURE, status="ready", version=S.LAYER_VERSIONS[S.LAYER_STRUCTURE])
        rows = [{"kind": "image", "shot": 0, "t": float(i)} for i in range(10)]
        vecs = [np.ones(64, dtype=np.float32) / np.sqrt(64.0) for _ in range(10)]
        vec_mod.write_layer(shelf, sha, rows, vecs, model="local-gemma2")
        shelf.set_layer(sha, S.LAYER_VECTORS, status="ready", version=S.LAYER_VERSIONS[S.LAYER_VECTORS])

    fi0 = lib_mod.get_file_index(shelf, f"{0:064x}")
    assert fi0 is not None and fi0.image_matrix is not None
    assert fi0.image_matrix.dtype == np.float16
    # Cosine similarity with float32 query still works accurately
    q = np.ones(64, dtype=np.float32) / np.sqrt(64.0)
    sims = fi0.image_matrix @ q
    assert np.allclose(sims, 1.0, atol=1e-2)

    # Adding a second 10-row file exceeds budget 15, so sha_0 is evicted
    fi1 = lib_mod.get_file_index(shelf, f"{1:064x}")
    assert fi1 is not None
    assert len(lib_mod._cache) == 1
    lib_mod.clear_cache()


def test_plan_dock_defers_webview_creation_until_shown_or_loaded(monkeypatch):
    import sys
    import qt_api

    created = []
    js_calls = []

    class FakeView:
        def __init__(self):
            created.append(1)
            self._page = SimpleNamespace(setWebChannel=lambda ch: None)
            self.loadFinished = SimpleNamespace(connect=lambda cb: None)

        def page(self):
            return self._page

        def load(self, url):
            pass

        def setHtml(self, html):
            pass

    class FakeDockBase:
        def __init__(self, *a, **kw):
            pass

        def setObjectName(self, *a):
            pass

        def setAllowedAreas(self, *a):
            pass

        def setMinimumSize(self, *a):
            pass

        def setWidget(self, *a):
            pass

        def show(self):
            pass

        def raise_(self):
            pass

    monkeypatch.setattr(qt_api, "QDockWidget", FakeDockBase)
    monkeypatch.setattr(qt_api, "QWebView", FakeView, raising=False)
    sys.modules.pop("windows.plan_dock_ui", None)
    from windows import plan_dock_ui as pd_mod

    monkeypatch.setattr(pd_mod, "web_embed_backend", lambda: "webkit")
    monkeypatch.setattr(pd_mod, "attach_webkit_window_object", lambda *a, **kw: None)
    monkeypatch.setattr(pd_mod, "run_js", lambda view, backend, code: js_calls.append(code))

    dock = pd_mod.PlanDock(None)
    assert created == []
    assert dock.web_view is None

    # First load_plan() creates the web view on demand
    dock.load_plan({"title": "My Plan", "steps": []})
    assert created == [1]
    assert dock.web_view is not None
