"""Physical RAM, discrete GPU VRAM, and adaptive budgets sized from host hardware."""

import ctypes
from functools import lru_cache
import os
import platform
import subprocess
import sys

_FLOOR = 128 * 1024 * 1024
_MIB = 1024 * 1024
_GIB = 1024 ** 3


def physical_ram_bytes():
    """Total physical RAM in bytes, or 0 when it cannot be read."""
    try:
        if platform.system() == "Windows":
            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            status = MEMORYSTATUSEX()
            status.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
                return int(status.ullTotalPhys)
            return 0
        return int(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES"))
    except Exception:
        return 0


@lru_cache(maxsize=1)
def discrete_gpu_vram_bytes():
    """Largest discrete GPU VRAM in bytes (0 on unified/integrated/unknown GPUs).

    Probed once via ``nvidia-smi`` so workstations with dedicated VRAM can
    unlock higher concurrency and cache ceilings while unified-memory laptops
    keep conservative budgets.
    """
    if sys.platform == "darwin":
        return 0  # Apple Silicon / macOS uses unified memory counted in physical_ram_bytes()
    try:
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0
        proc = subprocess.run(
            ["nvidia-smi", "--query-gpu=memory.total", "--format=csv,noheader,nounits"],
            capture_output=True,
            text=True,
            timeout=2.0,
            stdin=subprocess.DEVNULL,
            creationflags=flags,
        )
        if proc.returncode != 0:
            return 0
        best_mib = 0
        for line in (proc.stdout or "").splitlines():
            token = line.strip().split()[0] if line.strip() else ""
            if token.isdigit():
                best_mib = max(best_mib, int(token))
        return best_mib * _MIB
    except Exception:
        return 0


def ram_budget_bytes(wanted, ram=None):
    """*wanted* bytes, capped at a sixteenth of physical RAM (never under 128 MiB).

    8 GB allows 512 MiB per cache or queue, 16 GB allows 1 GiB. Unknown RAM
    leaves *wanted* as it is.
    """
    if ram is None:
        ram = physical_ram_bytes()
    if ram <= 0:
        return int(wanted)
    return int(min(wanted, max(_FLOOR, ram // 16)))


def single_frame_cache_bytes(width, height, ram=None):
    """Temporary cache budget for exporting a single full-resolution frame.

    Scales with project resolution (2x RGBA frame, 32 MiB floor) and respects
    ``ram_budget_bytes`` so single-frame export never duplicates the full
    preview cache (768 MiB–1 GiB) while still accommodating 4K/8K workstations.
    """
    w = max(1, int(width or 0))
    h = max(1, int(height or 0))
    wanted = max(32 * _MIB, w * h * 4 * 2)
    return ram_budget_bytes(wanted, ram=ram)


def preview_cache_cap_bytes(wanted, ram=None, vram=None):
    """Preview CacheMemory cap scaled to unified RAM vs discrete-GPU/high-RAM hosts.

    <=16 GB unified-memory laptops cap preview cache at 512 MiB to leave room for
    local models and OS/UI. Machines with >16 GB RAM or >=6 GB discrete VRAM get
    the full ``ram_budget_bytes`` allowance.
    """
    if ram is None:
        ram = physical_ram_bytes()
    if vram is None:
        vram = discrete_gpu_vram_bytes()
    base = ram_budget_bytes(wanted, ram=ram)
    if ram > 0 and ram <= 16 * _GIB and vram < 6 * _GIB:
        return int(min(base, 512 * _MIB))
    return base


def heavy_model_slots(ram=None, vram=None):
    """Max concurrent heavy (>1 GB) local ML models allowed on this machine."""
    if ram is None:
        ram = physical_ram_bytes()
    if vram is None:
        vram = discrete_gpu_vram_bytes()
    if (ram and ram >= 32 * _GIB) or vram >= 8 * _GIB:
        return 2
    return 1


def vector_cache_max_rows(ram=None):
    """Max in-memory vector index rows (stored as float16, ~1.5 KB/row at 768 dims)."""
    if ram is None:
        ram = physical_ram_bytes()
    if ram <= 0:
        return 80_000
    if ram <= 8 * _GIB:
        return 40_000
    if ram <= 16 * _GIB:
        return 80_000
    if ram <= 32 * _GIB:
        return 160_000
    return 250_000


def adaptive_proxy_workers(configured, ram=None, cpus=None):
    """Cap concurrent Optimize Preview transcode workers to prevent RAM/CPU thrash."""
    try:
        wanted = max(1, min(8, int(configured)))
    except (TypeError, ValueError):
        wanted = 1
    if ram is None:
        ram = physical_ram_bytes()
    if cpus is None:
        cpus = os.cpu_count() or 4
    if (ram and ram <= 16 * _GIB) or cpus <= 4:
        return 1
    if ram and ram <= 32 * _GIB:
        return min(wanted, max(2, cpus // 6))
    return min(wanted, max(2, cpus // 4))
