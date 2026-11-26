"""M9 performance probe: startup time, memory and per-frame cost of the real game.

Measures (headless, software renderer): app start to first drawn frame; one full frame (sim
step + effects + audio director + replay record + arena + HUD) over N frames of a CPU game,
reporting p50/p95/p99/max ms against the 16.7 ms budget of 60 fps; and process memory.
Usage: python game/tools/perf_probe.py [frames]
"""
import ctypes
import os
import statistics
import sys
import time
from pathlib import Path
from types import SimpleNamespace

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


def rss_mb():
    if os.name != "nt":
        return float("nan")

    class PMC(ctypes.Structure):
        _fields_ = [("cb", ctypes.c_ulong), ("PageFaultCount", ctypes.c_ulong), ("PeakWorkingSetSize", ctypes.c_size_t),
                    ("WorkingSetSize", ctypes.c_size_t), ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPagedPoolUsage", ctypes.c_size_t), ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaNonPagedPoolUsage", ctypes.c_size_t), ("PagefileUsage", ctypes.c_size_t),
                    ("PeakPagefileUsage", ctypes.c_size_t)]
    pmc = PMC()
    pmc.cb = ctypes.sizeof(PMC)
    k32, psapi = ctypes.windll.kernel32, ctypes.windll.psapi
    k32.GetCurrentProcess.restype = ctypes.c_void_p                     # 64-bit handle
    psapi.GetProcessMemoryInfo.argtypes = [ctypes.c_void_p, ctypes.POINTER(PMC), ctypes.c_ulong]
    psapi.GetProcessMemoryInfo(k32.GetCurrentProcess(), ctypes.byref(pmc), pmc.cb)
    return pmc.WorkingSetSize / 1e6, pmc.PeakWorkingSetSize / 1e6


def measure(frames=1800):
    t0 = time.perf_counter()
    import main
    app = main.App(SimpleNamespace(cpu=True, period=120, quick=True, smoke=0, seed=7, mode="5v5", shots=None))
    app._frame(set(), 1 / 60)
    startup = time.perf_counter() - t0
    times, spikes = [], []
    for i in range(frames):
        a = time.perf_counter()
        app._frame(set(), 1 / 60)
        ms = (time.perf_counter() - a) * 1000
        times.append(ms)
        if ms > 16.7:
            spikes.append((i, round(ms, 1), app.game.phase))
        if app.state != "game":
            app.start_game()
    times.sort()
    q = lambda f: times[min(len(times) - 1, int(f * len(times)))]   # noqa: E731
    return {"startup_s": startup, "p50": statistics.median(times), "p95": q(0.95), "p99": q(0.99), "max": times[-1],
            "mem": rss_mb(), "spikes": spikes}


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 1800
    r = measure(n)
    mem = r["mem"]
    print(f"startup {r['startup_s']:.2f}s   frame ms p50 {r['p50']:.1f}  p95 {r['p95']:.1f}  p99 {r['p99']:.1f}  "
          f"max {r['max']:.1f}  (budget 16.7)   memory {mem[0]:.0f} MB (peak {mem[1]:.0f} MB)")
    print("frames over budget:", len(r["spikes"]), r["spikes"][:8])
