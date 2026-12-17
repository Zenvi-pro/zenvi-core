"""Coordinate heavy local ML models so <=16 GB unified-memory laptops don't OOM/thrash.

Scales automatically via ``system_memory.heavy_model_slots()``:
- <=16 GB unified RAM: 1 heavy model slot at a time; evicts idle light models
  (EmbeddingGemma 2 Node worker, in-process People ONNX sessions) before launch.
- >=32 GB RAM or >=8 GB discrete GPU VRAM: 2 concurrent slots without aggressive eviction.
"""

from __future__ import annotations

from contextlib import contextmanager
import threading
from typing import Callable, Dict, Optional

from classes.logger import log
from classes.system_memory import heavy_model_slots


class LocalModelCoordinator:
    def __init__(self, slots: Optional[int] = None) -> None:
        self.slots = max(1, int(slots if slots is not None else heavy_model_slots()))
        self._sem = threading.BoundedSemaphore(self.slots)
        self._lock = threading.Lock()
        self._evictors: Dict[str, Callable[[], None]] = {}

    def register_evictor(self, name: str, fn: Callable[[], None]) -> None:
        with self._lock:
            self._evictors[name] = fn

    def evict_idle_models(self) -> None:
        with self._lock:
            items = list(self._evictors.items())
        for name, fn in items:
            try:
                fn()
            except Exception:
                log.debug("Idle model eviction failed for %s", name, exc_info=True)

    @contextmanager
    def lease(self, model_name: str):
        """Acquire a heavy-model slot, evicting idle light models on tight-RAM hosts."""
        self._sem.acquire()
        try:
            if self.slots <= 1:
                self.evict_idle_models()
            log.debug("Acquired local model lease for %s (slots=%d)", model_name, self.slots)
            yield
        finally:
            self._sem.release()


_coordinator: Optional[LocalModelCoordinator] = None
_coordinator_lock = threading.Lock()


def _default_evict_embedder() -> None:
    from classes.media_index import embedder
    embedder.close_shared()


def _default_evict_people() -> None:
    from classes.media_index import people_models
    people_models.clear_sessions()


def get_coordinator() -> LocalModelCoordinator:
    global _coordinator
    if _coordinator is not None:
        return _coordinator
    with _coordinator_lock:
        if _coordinator is None:
            coord = LocalModelCoordinator()
            coord.register_evictor("local_embedder", _default_evict_embedder)
            coord.register_evictor("people_onnx", _default_evict_people)
            _coordinator = coord
        return _coordinator


def heavy_model_lease(model_name: str):
    return get_coordinator().lease(model_name)
