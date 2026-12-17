"""
 @file
 @brief Lightweight thumbnail request manager for the QWidget timeline backend.
 @author Jonathan Thomas <jonathan@openshot.org>

 @section LICENSE

 Copyright (c) 2008-2025 OpenShot Studios, LLC
 (http://www.openshotstudios.com). This file is part of
 OpenShot Video Editor (http://www.openshot.org), an open-source project
 dedicated to delivering high quality video editing and animation solutions
 to the world.

 OpenShot Video Editor is free software: you can redistribute it and/or modify
 it under the terms of the GNU General Public License as published by
 the Free Software Foundation, either version 3 of the License, or
 (at your option) any later version.

 OpenShot Video Editor is distributed in the hope that it will be useful,
 but WITHOUT ANY WARRANTY; without even the implied warranty of
 MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
 GNU General Public License for more details.

 You should have received a copy of the GNU General Public License
 along with OpenShot Library.  If not, see <http://www.gnu.org/licenses/>.
 """

from collections import OrderedDict, deque

from qt_api import QObject, QThread, QTimer, pyqtSignal, pyqtSlot
from qt_api import QImage, release_to_cpp

from classes.logger import log
from classes.thumbnail import GetThumbPath, RoundFrameToThumbnailGrid, resolve_thumbnail_path

# Cap pending work so fast scroll/zoom cannot unbounded-queue the machine.
_MAX_PENDING_JOBS = 64


def _file_fingerprint(file_id):
    """Best-effort fingerprint lookup for media-cache thumbnail paths."""
    try:
        from classes.query import File

        f = File.get(id=file_id)
        if f and isinstance(getattr(f, "data", None), dict):
            return f.data.get("fingerprint")
    except Exception:
        return None
    return None


def _file_fps(file_id):
    """Best-effort source FPS for a file id (0.0 when unknown)."""
    try:
        from classes.query import File

        f = File.get(id=file_id)
        fps = f.data.get("fps", {}) if f and isinstance(getattr(f, "data", None), dict) else {}
        num = float(fps.get("num", 0.0) or 0.0)
        den = float(fps.get("den", 1.0) or 1.0)
        return (num / den) if num > 0.0 and den > 0.0 else 0.0
    except Exception:
        return 0.0


def prewarmed_thumb_path(file_id, frame, fingerprint=None):
    """Nearest Optimize-Preview pre-warmed thumbnail (coarse frame grid), or ""."""
    fps = _file_fps(file_id)
    if fps <= 0.0:
        return ""
    rounded = RoundFrameToThumbnailGrid(frame, fps)
    if rounded == int(frame or 0):
        return ""
    return existing_thumb_path(file_id, rounded, fingerprint=fingerprint)


def existing_thumb_path(file_id, frame, fingerprint=None):
    """Resolve an on-disk thumbnail path without generating a new one."""
    file_id = str(file_id or "")
    frame = int(frame or 0)
    if not file_id or frame <= 0:
        return ""
    if fingerprint is None:
        fingerprint = _file_fingerprint(file_id)
    return resolve_thumbnail_path(file_id, frame, fingerprint=fingerprint) or ""


def load_thumbnail_image(file_id, frame, *, clear_cache=False, attempts=1):
    """Load a thumbnail off the GUI thread as a QImage (thread-safe).

    Tries an existing on-disk file first, then asks GetThumbPath to generate.
    """
    path = ""
    if clear_cache:
        try:
            path = GetThumbPath(file_id, frame, clear_cache=True, attempts=attempts) or ""
        except Exception:
            log.warning(
                "Thumbnail force-refresh failed for file_id=%s frame=%s",
                file_id,
                frame,
                exc_info=1,
            )
            path = ""
    else:
        path = existing_thumb_path(file_id, frame)
        if not path:
            path = prewarmed_thumb_path(file_id, frame)
        if not path:
            try:
                path = GetThumbPath(file_id, frame, attempts=attempts) or ""
            except Exception:
                log.warning(
                    "Thumbnail request failed for file_id=%s frame=%s",
                    file_id,
                    frame,
                    exc_info=1,
                )
                path = ""
    if not path:
        return QImage(), ""
    # Existence re-check belongs here (worker thread), not in paintEvent.
    import os

    if not os.path.exists(path):
        return QImage(), ""
    image = QImage(path)
    if image.isNull():
        return QImage(), path
    return image, path


class _ThumbnailWorker(QObject):
    """Worker object that resolves thumbnail images on a background thread."""

    thumbnail_ready = pyqtSignal(str, int, object, int)
    _max_pending = _MAX_PENDING_JOBS
    _attempts = 1

    def __init__(self, max_pending=_MAX_PENDING_JOBS, attempts=1):
        super().__init__()
        self._queue = deque()
        self._max_pending = max_pending
        self._attempts = attempts
        self._processing = False
        self._current_generation = 0
        self._drain_scheduled = False
        self._stopping = False

    def stop(self):
        """Stop after the current job (call from any thread; queued slots
        cannot reach a worker that is busy with a slow thumbnail)."""
        self._stopping = True

    @pyqtSlot(object)
    def enqueue_batch(self, jobs):
        """Accept a bounded batch from the manager; schedule one drain."""
        if not jobs:
            return
        for job in jobs:
            if not isinstance(job, (tuple, list)) or len(job) < 5:
                continue
            clip_id, file_id, frame, generation, clear_cache = job[:5]
            generation = int(generation or 0)
            if generation < self._current_generation:
                continue
            if generation > self._current_generation:
                self._current_generation = generation
                self._queue = deque(
                    j for j in self._queue if j[3] >= self._current_generation
                )
            clip_id, frame = str(clip_id or ""), int(frame or 0)
            clear_cache = bool(clear_cache)
            # One queued job per slot: a repeat request replaces the waiting
            # one, and never drops a force-refresh it was merged with.
            for queued in self._queue:
                if queued[0] == clip_id and queued[2] == frame:
                    self._queue.remove(queued)
                    clear_cache = clear_cache or queued[4]
                    break
            self._queue.append(
                (clip_id, str(file_id or ""), frame, generation, clear_cache)
            )
        while self._max_pending and len(self._queue) > self._max_pending:
            self._queue.popleft()
        self._schedule_drain()

    @pyqtSlot()
    def clear_pending(self):
        """Discard any pending thumbnail work."""
        self._queue.clear()
        self._processing = False
        self._drain_scheduled = False

    def _schedule_drain(self):
        if self._drain_scheduled or self._processing:
            return
        self._drain_scheduled = True
        # Queued so new enqueue_batch slots can coalesce into the deque first.
        QTimer.singleShot(0, self._process_next)

    def _process_next(self):
        self._drain_scheduled = False
        if self._processing:
            return
        self._processing = True
        try:
            while self._queue and not self._stopping:
                # Drain newest viewport requests first (LIFO) so scrubbing/zooming stays crisp.
                clip_id, file_id, frame, generation, clear_cache = self._queue.pop()
                if generation < self._current_generation:
                    continue
                image = QImage()
                if clip_id and file_id and frame > 0:
                    image, _path = load_thumbnail_image(
                        file_id, frame, clear_cache=clear_cache, attempts=self._attempts
                    )
                self.thumbnail_ready.emit(clip_id, frame, image, generation)
        finally:
            self._processing = False
            if self._queue:
                self._schedule_drain()


class TimelineThumbnailManager(QObject):
    """Qt helper that forwards thumbnail requests to a worker thread.

    Requests are coalesced and bounded on the caller thread before any
    cross-thread Qt queued delivery, so paint storms cannot unbounded-queue
    the worker event loop.

    The Project Files model runs its own instance with ``max_pending=None``:
    its rows are not repainted into asking again, so no request may be dropped
    (there is at most one per file anyway).
    """

    thumbnail_ready = pyqtSignal(str, int, object, int)
    _request_batch = pyqtSignal(object)
    _clear_jobs = pyqtSignal()
    _max_pending = _MAX_PENDING_JOBS

    def __init__(self, parent=None, *, max_pending=_MAX_PENDING_JOBS, attempts=1,
                 thread_name="timeline_thumbnail"):
        super().__init__(parent)
        self._thread = QThread(self)
        self._thread.setObjectName(thread_name)
        self._max_pending = max_pending
        self._worker = _ThumbnailWorker(max_pending=max_pending, attempts=attempts)
        self._worker.moveToThread(self._thread)
        self._pending = OrderedDict()
        self._emit_scheduled = False
        self._request_batch.connect(self._worker.enqueue_batch)
        self._clear_jobs.connect(self._worker.clear_pending)
        self._worker.thumbnail_ready.connect(self.thumbnail_ready)
        self._thread.start()

    def request_thumbnail(
        self, clip_id, file_id, frame, generation, clear_cache=False
    ):
        """Queue a thumbnail request (coalesced per slot, at most max_pending outstanding)."""
        clip_id = str(clip_id or "")
        file_id = str(file_id or "")
        frame = int(frame or 0)
        generation = int(generation or 0)
        key = (clip_id, frame)
        clear_cache = bool(clear_cache)
        # Newer generation for the same slot replaces older; a force-refresh
        # already pending for the slot is kept.
        if key in self._pending:
            clear_cache = clear_cache or self._pending.pop(key)[4]
        self._pending[key] = (
            clip_id,
            file_id,
            frame,
            generation,
            clear_cache,
        )
        while self._max_pending and len(self._pending) > self._max_pending:
            self._pending.popitem(last=False)
        if not self._emit_scheduled:
            self._emit_scheduled = True
            QTimer.singleShot(0, self._flush_pending)

    def _flush_pending(self):
        self._emit_scheduled = False
        if not self._pending:
            return
        jobs = list(self._pending.values())
        self._pending.clear()
        self._request_batch.emit(jobs)

    def clear_pending(self):
        """Drop any pending requests."""
        self._pending.clear()
        self._emit_scheduled = False
        self._clear_jobs.emit()

    def shutdown(self):
        """Stop the worker thread."""
        if self._thread is None:
            return
        self.clear_pending()
        self._worker.stop()
        was_running = self._thread.isRunning()
        if was_running:
            name = self._thread.objectName()
            self._thread.quit()
            stopped = self._thread.wait(2000)
            log.info(
                "Thumbnail thread %s stop result running_before=%s running_after=%s",
                name,
                was_running,
                self._thread.isRunning(),
            )
            if not stopped:
                # Still inside a job (a thumbnail the server is decoding) that
                # cannot be interrupted. Destroying a running QThread aborts the
                # process, so leave the thread and its worker to process exit.
                log.warning("Thumbnail thread %s did not stop within 2 seconds; "
                            "leaving it to process exit", name)
                self._thread.setParent(None)
                release_to_cpp(self._thread)
                release_to_cpp(self._worker)
                self._thread = None
                return
        self._worker.deleteLater()
        self._thread.deleteLater()
        self._thread = None
