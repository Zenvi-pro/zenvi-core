"""Regression tests for timeline repaint, clip-cache invalidation, scopes, and profile caching."""

from __future__ import annotations

import math
import os
from types import SimpleNamespace

import numpy as np


def _ensure_qwidget_stubs(monkeypatch):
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
    sys.modules.pop("windows.views.timeline_backend.qwidget.playhead", None)


def test_update_playback_cache_does_not_dirty_static_pixmap(monkeypatch):
    _ensure_qwidget_stubs(monkeypatch)
    from windows.views.timeline_backend.qwidget import base as base_mod

    qwidget_updates = []

    class FakeBase:
        _playback_cache_ranges = []
        _static_dirty = False
        update_playback_cache = base_mod.TimelineWidgetBase.update_playback_cache

        def update(self, *args):
            self._static_dirty = True

    inst = FakeBase()
    orig_qwidget_update = base_mod.QWidget.update
    base_mod.QWidget.update = lambda self, *a: qwidget_updates.append(a)
    try:
        inst.update_playback_cache({"ranges": [{"start_seconds": 0.0, "end_seconds": 5.0}]})
    finally:
        base_mod.QWidget.update = orig_qwidget_update

    assert inst._playback_cache_ranges == [(0.0, 5.0)]
    assert inst._static_dirty is False, "300ms cache poll must not invalidate _static_pixmap"
    assert len(qwidget_updates) == 1


def test_update_playhead_pos_deduplicates_same_frame(monkeypatch):
    _ensure_qwidget_stubs(monkeypatch)
    from windows.views.timeline_backend.qwidget import playhead as ph_mod

    updates = []

    class FakeTimeline:
        current_frame = 10
        update_playhead_pos = ph_mod.PlayheadMixin.update_playhead_pos

    inst = FakeTimeline()
    orig = ph_mod.QWidget.update
    ph_mod.QWidget.update = lambda self, *a: updates.append(a)
    try:
        inst.update_playhead_pos(10)
        assert updates == []
        inst.update_playhead_pos(11)
        assert len(updates) == 1
        inst.update_playhead_pos(11)
        assert len(updates) == 1
    finally:
        ph_mod.QWidget.update = orig


def test_clip_painter_invalidate_single_clip_preserves_other_clips():
    from windows.views.timeline_backend.paint.clip import ClipPainter
    from windows.views.timeline_backend.paint.byte_lru import ByteBudgetLRU

    painter = ClipPainter.__new__(ClipPainter)
    painter.clip_cache = ByteBudgetLRU()
    painter._retime_preview_cache = {}
    painter.clip_cache[("C1", 100, 40, None, 1.0, 0.0, 5.0, True, True)] = ("pix1", 0, [], False, None)
    painter.clip_cache[("C2", 100, 40, None, 1.0, 0.0, 5.0, True, True)] = ("pix2", 0, [], False, None)
    painter._retime_preview_cache["C1"] = {"pix": "pix1"}
    painter._retime_preview_cache["C2"] = {"pix": "pix2"}

    painter.invalidate_clip_render("C1")

    remaining_ids = {k[0] for k in painter.clip_cache.keys()}
    assert remaining_ids == {"C2"}
    assert "C1" not in painter._retime_preview_cache
    assert "C2" in painter._retime_preview_cache


def test_waveform_scope_vectorized_buffer_matches_reference_formula(monkeypatch):
    import openshot
    import qt_api

    for attr, val in (("BEZIER", 0), ("LINEAR", 1), ("CONSTANT", 2), ("AUTO", 0)):
        monkeypatch.setattr(openshot, attr, val, raising=False)
    from windows import scope_panel as sp_mod

    columns, bins = 8, 6
    flat = [0] * (columns * bins)
    flat[0 * bins + 0] = 4   # col=0, bin=0 -> row=5
    flat[3 * bins + 4] = 16  # col=3, bin=4 -> row=1
    rgb = (220, 60, 120)

    out = sp_mod._waveform_rgb_bytes(flat, columns, bins, rgb)
    assert isinstance(out, bytes)
    assert len(out) == columns * bins * 3

    # Compare pixel-by-pixel against exact scalar reference formula
    max_val = 16
    expected = bytearray(columns * bins * 3)
    for col in range(columns):
        for b in range(bins):
            c = flat[col * bins + b]
            if not c:
                continue
            t = min(255, int(math.sqrt(c / max_val) * 255))
            row = bins - 1 - b
            idx = (row * columns + col) * 3
            expected[idx] = rgb[0] * t // 255
            expected[idx + 1] = rgb[1] * t // 255
            expected[idx + 2] = rgb[2] * t // 255

    assert out == bytes(expected)


def test_project_data_get_profile_caches_directory_scan(monkeypatch, tmp_path):
    from classes import info
    from classes import project_data as pd_mod

    profiles_dir = tmp_path / "profiles"
    legacy_dir = profiles_dir / "legacy"
    user_dir = tmp_path / "user_profiles"
    legacy_dir.mkdir(parents=True)
    user_dir.mkdir(parents=True)
    for name in ("hd_1080p_30", "hd_720p_30", "uhd_4k_60"):
        (profiles_dir / name).write_text(f"description={name}\n", encoding="utf-8")

    monkeypatch.setattr(info, "PROFILES_PATH", str(profiles_dir))
    monkeypatch.setattr(info, "USER_PROFILES_PATH", str(user_dir))

    opens = []

    class FakeProfile:
        def __init__(self, path):
            opens.append(path)
            name = os.path.basename(path)
            self.info = SimpleNamespace(
                description=name,
                width=1920,
                height=1080,
                fps=SimpleNamespace(num=30, den=1),
                pixel_ratio=SimpleNamespace(num=1, den=1),
                display_ratio=SimpleNamespace(num=16, den=9),
            )

        def Key(self):
            return self.info.description

    monkeypatch.setattr(pd_mod.openshot, "Profile", FakeProfile, raising=False)

    store = pd_mod.ProjectDataStore.__new__(pd_mod.ProjectDataStore)
    store._data = {}
    store.apply_profile = lambda p: p

    p1 = store.get_profile("hd_1080p_30")
    first_scan_opens = len(opens)
    assert p1 is not None and p1.info.description == "hd_1080p_30"

    # Second lookup should hit the cached description -> path index (<=1 Profile load, not full scan)
    p2 = store.get_profile("hd_720p_30")
    assert p2 is not None and p2.info.description == "hd_720p_30"
    assert len(opens) - first_scan_opens <= 1


def test_finish_clip_drag_uses_update_batch_for_multi_item_commits():
    clip_py = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "src",
        "windows",
        "views",
        "timeline_backend",
        "qwidget",
        "clip.py",
    )
    with open(clip_py, encoding="utf-8") as fh:
        src = fh.read()
    start = src.index("def _finishClipDrag(")
    end = src.index("\n    def ", start + 10)
    body = src[start:end]
    assert "update_batch.batch()" in body
