"""Regression tests for core performance, hardware scaling, and thread-safety fixes."""

from __future__ import annotations

import ast
import json
import os
import threading
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest


# 1. JsonDataStore O(1) indexed lookup without JSON roundtrip


def test_json_data_store_get_avoids_json_roundtrip_and_isolates_mutables(monkeypatch):
    from classes import json_data

    store = json_data.JsonDataStore()
    store._data = [
        {"setting": "theme", "value": "dark"},
        {"setting": "cache-limit-mb", "value": 512},
        {"setting": "recent", "value": ["a.osp", "b.osp"]},
        {"setting": "nested", "value": {"k": [1, 2]}},
    ]

    def fail_json(*args, **kwargs):
        raise AssertionError("JsonDataStore.get() should not serialize/parse JSON")

    monkeypatch.setattr(json_data.json, "dumps", fail_json)
    monkeypatch.setattr(json_data.json, "loads", fail_json)

    assert store.get("theme") == "dark"
    assert store.get("THEME") == "dark"
    assert store.get("cache-limit-mb") == 512
    assert store.get("missing") is None

    # Mutating returned containers must not mutate internal store state
    recent = store.get("recent")
    recent.append("c.osp")
    assert store.get("recent") == ["a.osp", "b.osp"]

    nested = store.get("nested")
    nested["k"].append(3)
    assert store.get("nested") == {"k": [1, 2]}

    # Updates via set() and full _data replacement stay visible
    store.set("theme", "light")
    assert store.get("theme") == "light"

    store._data = [{"setting": "theme", "value": "retro"}]
    assert store.get("theme") == "retro"
    assert store.get("cache-limit-mb") is None


def test_json_data_store_dict_mode_avoids_json_roundtrip(monkeypatch):
    from classes import json_data

    store = json_data.JsonDataStore()
    store._data = {"width": 1920, "clips": [{"id": "c1"}]}

    def fail_json(*args, **kwargs):
        raise AssertionError("JsonDataStore.get() should not serialize/parse JSON")

    monkeypatch.setattr(json_data.json, "dumps", fail_json)
    monkeypatch.setattr(json_data.json, "loads", fail_json)

    assert store.get("width") == 1920
    clips = store.get("clips")
    clips.append({"id": "c2"})
    assert store.get("clips") == [{"id": "c1"}]


# 2. Bytecode caching disabled only on frozen macOS bundles


def test_launch_only_disables_bytecode_on_frozen_macos():
    launch_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "src",
        "launch.py",
    )
    with open(launch_path, encoding="utf-8") as fh:
        source = fh.read()
    tree = ast.parse(source)

    # Extract _should_disable_bytecode without importing full launch.py (which imports Qt/openshot)
    fn_node = next(
        (n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_should_disable_bytecode"),
        None,
    )
    assert fn_node is not None, "launch.py should define _should_disable_bytecode(platform, frozen)"

    ns: dict = {}
    exec(compile(ast.Module(body=[fn_node], type_ignores=[]), launch_path, "exec"), ns)
    fn = ns["_should_disable_bytecode"]

    assert fn("darwin", True) is True
    assert fn("darwin", False) is False
    assert fn("win32", True) is False
    assert fn("win32", False) is False
    assert fn("linux", True) is False
    assert fn("linux", False) is False


# 3. Adaptive hardware scaling (RAM + CPU)


def test_single_frame_cache_bytes_scales_with_resolution_and_ram():
    from classes.system_memory import single_frame_cache_bytes

    MIB = 1024 ** 2
    GIB = 1024 ** 3

    # 1080p frame export should NOT allocate 768 MiB on a 16 GB laptop
    hd_16g = single_frame_cache_bytes(1920, 1080, ram=16 * GIB)
    assert 32 * MIB <= hd_16g <= 64 * MIB

    # 4K frame export (~63 MiB) scales above 1080p and stays well below 768 MiB
    uhd4k_16g = single_frame_cache_bytes(3840, 2160, ram=16 * GIB)
    assert hd_16g < uhd4k_16g <= 128 * MIB

    # 8K on a high-RAM workstation scales up cleanly above 4K (~253 MiB)
    uhd8k_64g = single_frame_cache_bytes(7680, 4320, ram=64 * GIB)
    assert uhd8k_64g > uhd4k_16g and uhd8k_64g >= 250 * MIB

    # Low-RAM 8 GB laptop still respects ram_budget_bytes ceiling (512 MiB)
    uhd8k_8g = single_frame_cache_bytes(7680, 4320, ram=8 * GIB)
    assert uhd8k_8g <= 512 * MIB


def test_default_thread_counts_scales_with_cpu_count():
    from classes.settings import default_thread_counts

    low_omp, low_ff = default_thread_counts(cpu_count=4)
    mid_omp, mid_ff = default_thread_counts(cpu_count=12)
    high_omp, high_ff = default_thread_counts(cpu_count=32)

    # Low-core laptops shouldn't oversubscribe 12+8 threads
    assert 2 <= low_omp <= 4
    assert 2 <= low_ff <= 4
    # Mid-range laptops scale up naturally
    assert low_omp < mid_omp <= 12
    assert low_ff <= mid_ff <= 8
    # High-core workstations scale above 12/8
    assert high_omp > mid_omp
    assert high_ff >= mid_ff


# 4. UpdateManager listener isolation & undo/redo IgnoreUpdates safety


def test_dispatch_action_isolates_failing_listener():
    from classes.updates import UpdateAction, UpdateManager

    mgr = UpdateManager()
    seen = []

    class BadListener:
        def changed(self, action):
            raise RuntimeError("boom")

    class GoodListener:
        def changed(self, action):
            seen.append(action.type)

    mgr.add_listener(BadListener())
    mgr.add_listener(GoodListener())
    mgr.dispatch_action(UpdateAction("update", ["clips"], {}))

    assert seen == ["update"]


def test_undo_always_restores_ignore_updates_on_error(monkeypatch):
    from classes import updates as updates_mod
    from classes.updates import UpdateAction, UpdateManager

    emitted = []

    class FakeSignal:
        def emit(self, *args):
            emitted.append(args)

    fake_win = SimpleNamespace(
        IgnoreUpdates=FakeSignal(),
        removeSelection=lambda *a: None,
        show_property_timer=SimpleNamespace(stop=lambda: None, timeout=SimpleNamespace(emit=lambda: None)),
        selection_timer=SimpleNamespace(stop=lambda: None, timeout=SimpleNamespace(emit=lambda: None)),
        verifySelections=lambda: None,
    )
    fake_app = SimpleNamespace(window=fake_win, processEvents=lambda: None)
    monkeypatch.setattr(updates_mod, "get_app", lambda: fake_app)

    mgr = UpdateManager()
    a1 = UpdateAction("update", ["clips", {"id": "c1"}], {"position": 1}, transaction="tx1")
    a1.old_values = {"position": 0}
    a2 = UpdateAction("update", ["clips", {"id": "c2"}], {"position": 2}, transaction="tx1")
    a2.old_values = {"position": 0}
    mgr.actionHistory.extend([a1, a2])

    def explode(_action):
        raise RuntimeError("listener blew up")

    monkeypatch.setattr(mgr, "dispatch_action", explode)

    with pytest.raises(RuntimeError):
        mgr.undo()

    assert emitted[0] == (True, True)
    assert emitted[-1] == (False, True)


# 5. timeline_lock protection across background render & proxy service


def test_background_render_acquires_timeline_lock(tmp_path):
    from classes.export_acceleration.background_render import BackgroundRenderManager

    events = []

    class TrackingLock:
        def __init__(self):
            self.held = 0

        def __enter__(self):
            self.held += 1
            events.append("enter")

        def __exit__(self, *args):
            self.held -= 1
            events.append("exit")

    lock = TrackingLock()

    class FakeTimeline:
        info = SimpleNamespace(width=1920, height=1080, fps=SimpleNamespace(num=30, den=1))

        def GetMaxFrame(self):
            assert lock.held > 0, "GetMaxFrame called without timeline_lock"
            return 2

        def GetFrame(self, n):
            assert lock.held > 0, "GetFrame called without timeline_lock"
            return None

    mgr = BackgroundRenderManager(
        get_timeline=lambda: FakeTimeline(),
        get_project_data=lambda: {"clips": []},
        is_user_busy=lambda: False,
        enabled_warm=True,
        enabled_disk=True,
        render_root=str(tmp_path),
        get_timeline_lock=lambda: lock,
    )
    mgr._warm_one_chunk()
    mgr._disk_one_chunk()
    assert "enter" in events and lock.held == 0


def test_proxy_service_runtime_update_acquires_timeline_lock(monkeypatch):
    from classes import proxy_service as ps_mod
    from classes import query as query_mod

    class TrackingLock:
        def __init__(self):
            self.held = 0

        def __enter__(self):
            self.held += 1

        def __exit__(self, *args):
            self.held -= 1

    lock = TrackingLock()
    called = []

    class FakeTimeline:
        def ApplyJsonDiff(self, payload):
            assert lock.held > 0, "ApplyJsonDiff called without timeline_lock"
            called.append("diff")

        def ClearAllCache(self, deep):
            assert lock.held > 0, "ClearAllCache called without timeline_lock"
            called.append("clear")

    win = SimpleNamespace(
        timeline_sync=SimpleNamespace(timeline=FakeTimeline(), timeline_lock=lock),
        refreshFrameSignal=SimpleNamespace(emit=lambda: called.append("refresh")),
    )
    svc = ps_mod.ProxyService.__new__(ps_mod.ProxyService)
    svc.win = win
    svc.rewrite_json_for_preview = lambda payload: payload
    svc._payload_references_file = lambda data, fid: data.get("file_id") == fid

    fake_clip = SimpleNamespace(id="c1", data={"id": "c1", "file_id": "f1"})
    monkeypatch.setattr(query_mod.Clip, "filter", classmethod(lambda cls, **kw: [fake_clip]))
    monkeypatch.setattr(query_mod.Transition, "filter", classmethod(lambda cls, **kw: []))

    assert svc.apply_runtime_updates_for_files(["f1"]) is True
    assert called == ["diff", "clear", "refresh"]
    assert lock.held == 0


# 6. LocalEmbedder zombie-free kill, malformed JSON handling, and shared close


def test_local_embedder_stop_waits_after_kill_and_handles_bad_json():
    from classes.media_index import embedder as emb_mod

    emb = emb_mod.LocalEmbedder()
    waits = []
    killed = []

    class StuckProc:
        def __init__(self):
            self.stdin = SimpleNamespace(
                write=lambda _: (_ for _ in ()).throw(OSError("broken pipe")),
                flush=lambda: None,
            )

        def poll(self):
            return None

        def kill(self):
            killed.append(1)

        def wait(self, timeout=None):
            waits.append(timeout)
            return -9

    emb._proc = StuckProc()
    emb._stop()
    assert killed == [1]
    assert len(waits) == 1  # waited after kill so no zombie remains

    # Malformed JSON from worker raises EmbedError and stops worker instead of leaking ValueError
    stopped = []

    class BadStdout:
        def readline(self):
            return "not-valid-json\n"

    emb._proc = SimpleNamespace(stdout=BadStdout())
    emb._stop = lambda: stopped.append(1)
    with pytest.raises(emb_mod.EmbedError):
        emb._read(timeout=5.0)
    assert stopped == [1]


def test_embedder_close_shared_closes_existing_without_spawning():
    from classes.media_index import embedder as emb_mod

    closed = []
    fake = SimpleNamespace(close=lambda: closed.append(1))
    with emb_mod._shared_lock:
        old = dict(emb_mod._shared)
        emb_mod._shared.clear()
        emb_mod._shared["fake"] = fake
    try:
        emb_mod.close_shared()
        assert closed == [1]
        assert emb_mod._shared == {}
    finally:
        with emb_mod._shared_lock:
            emb_mod._shared.update(old)


# 7. Shutdown ordering stops preview_thread before closing audio / deleting videoPreview


def test_shutdown_sequence_stops_preview_before_deleting_video_preview():
    mw_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "src",
        "windows",
        "main_window.py",
    )
    with open(mw_path, encoding="utf-8") as fh:
        source = fh.read()

    start = source.index("def _shutdown_sequence(")
    end = source.index("def _set_restore_project_path(", start)
    body = source[start:end]

    idx_kill = body.index("self.preview_thread.kill()")
    idx_stop = body.index("self.preview_parent.Stop()")
    idx_audio = body.index("self.preview_thread.player.CloseAudioDevice()")
    idx_delete = body.index("self.videoPreview.deleteLater()")

    assert idx_kill < idx_stop < idx_audio
    assert idx_stop < idx_delete


def _import_preview_thread(monkeypatch):
    import sys
    import openshot
    import qt_api

    for attr, val in (("BEZIER", 0), ("LINEAR", 1), ("CONSTANT", 2), ("AUTO", 0), ("PLAYBACK_PLAY", 1)):
        monkeypatch.setattr(openshot, attr, val, raising=False)
    monkeypatch.setattr(openshot, "FrameScope", lambda: SimpleNamespace(), raising=False)
    if qt_api.QObject is object:
        monkeypatch.setattr(qt_api, "QObject", type("_QObject", (), {}))
    sys.modules.pop("windows.preview_thread", None)
    from windows import preview_thread as pt_mod
    return pt_mod


def test_player_worker_scope_analysis_acquires_timeline_lock(monkeypatch):
    pt_mod = _import_preview_thread(monkeypatch)

    class TrackingLock:
        def __init__(self):
            self.held = 0

        def __enter__(self):
            self.held += 1

        def __exit__(self, *args):
            self.held -= 1

    lock = TrackingLock()
    got_frame = []

    class FakeTimeline:
        def GetFrame(self, n):
            assert lock.held > 0, "run_scope_analysis called timeline.GetFrame without timeline_lock"
            got_frame.append(n)
            return None

    fake_app = SimpleNamespace(
        window=SimpleNamespace(timeline_sync=SimpleNamespace(timeline=FakeTimeline(), timeline_lock=lock)),
    )
    monkeypatch.setattr(pt_mod, "get_app", lambda: fake_app)

    worker = pt_mod.PlayerWorker.__new__(pt_mod.PlayerWorker)
    worker.scope_ready = SimpleNamespace(emit=lambda *a: None)
    worker.current_mode = 0
    worker.player = SimpleNamespace(Mode=lambda: 0)
    worker.run_scope_analysis(5, False, False, False, False, None, None, None)
    assert got_frame == [5]
    assert lock.held == 0


def test_player_worker_check_audio_device_marshals_sample_rate_update_to_gui(monkeypatch):
    pt_mod = _import_preview_thread(monkeypatch)

    dispatched = []
    direct_updates = []

    class FakeSettings:
        def __init__(self):
            self.vals = {
                "default-samplerate": 48000,
                "playback-audio-device": "dev||type",
            }

        def get(self, k):
            return self.vals.get(k)

        def set(self, k, v):
            self.vals[k] = v

    class FakeProject:
        has_unsaved_changes = False

        def get(self, k):
            return 48000

    class FakeUpdates:
        def update_untracked(self, key, val):
            direct_updates.append((key, val))

    fake_app = SimpleNamespace(
        get_settings=lambda: FakeSettings(),
        project=FakeProject(),
        updates=FakeUpdates(),
    )
    monkeypatch.setattr(pt_mod, "get_app", lambda: fake_app)

    def fake_invoke_on_gui(fn, *args, **kwargs):
        dispatched.append(fn)

    monkeypatch.setattr(pt_mod, "invoke_on_gui", fake_invoke_on_gui, raising=False)

    worker = pt_mod.PlayerWorker.__new__(pt_mod.PlayerWorker)
    worker.error_found = SimpleNamespace(emit=lambda *a: None)
    worker.player = SimpleNamespace(
        GetError=lambda: "",
        GetDefaultSampleRate=lambda: 44100.0,
        GetCurrentAudioDevice=lambda: SimpleNamespace(get_name=lambda: "dev", get_type=lambda: "type"),
    )
    worker.CheckAudioDevice()

    # Must queue onto GUI thread instead of calling updates.update_untracked directly on worker thread
    assert direct_updates == []
    assert len(dispatched) == 1
    dispatched[0]()
    assert direct_updates == [(["sample_rate"], 44100)]


def test_track_actions_noop_when_no_track_selected():
    import ast
    import textwrap

    mw_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "src",
        "windows",
        "main_window.py",
    )
    with open(mw_path, encoding="utf-8") as fh:
        source = fh.read()
    tree = ast.parse(source)
    lines = source.splitlines()

    target_names = (
        "actionRemoveTrack_trigger",
        "actionLockTrack_trigger",
        "actionUnlockTrack_trigger",
        "actionRenameTrack_trigger",
    )
    methods = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name in target_names:
            snippet = textwrap.dedent("\n".join(lines[node.lineno - 1 : node.end_lineno]))
            methods[node.name] = snippet

    assert set(methods) == set(target_names)

    ops_called = []
    ns = {
        "log": SimpleNamespace(debug=lambda *a: None, info=lambda *a: None),
        "get_app": lambda: SimpleNamespace(
            _tr=lambda s: s,
            project=SimpleNamespace(get=lambda k: [{"id": "t1", "number": 1}, {"id": "t2", "number": 2}]),
        ),
        "track_ops": SimpleNamespace(
            remove_track=lambda *a, **kw: ops_called.append(("remove", a)),
            set_track_lock=lambda *a, **kw: ops_called.append(("lock", a)),
            rename_track=lambda *a, **kw: ops_called.append(("rename", a)),
        ),
        "Track": SimpleNamespace(get=lambda **kw: None),
        "QMessageBox": SimpleNamespace(warning=lambda *a: None),
        "QInputDialog": SimpleNamespace(getText=lambda *a, **kw: ("", False)),
    }
    for snippet in methods.values():
        exec(compile(snippet, mw_path, "exec"), ns)

    win = SimpleNamespace(
        selected_tracks=[],
        deselect_removed_item=lambda *a: None,
        refreshFrameSignal=SimpleNamespace(emit=lambda: ops_called.append(("refresh",))),
    )
    for name in target_names:
        ns[name](win)

    # Also verify rename handles a stale/deleted selected track ID gracefully
    win.selected_tracks = ["missing-track"]
    ns["actionRenameTrack_trigger"](win)

    assert ops_called == []


