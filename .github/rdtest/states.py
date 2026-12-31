# TEST ONLY. Asks Windows every 5 ms on the controlled computer what our program asks, in the same order: is this session locked, and does a screen saver run.
# Writes every change, and every pause between two readings that was longer than 20 ms, so that a gap nobody looked into cannot pass for "no gap".
# A program of its own: taking pictures in the same one would tear holes into the readings
import ctypes, json, sys, time
from ctypes import wintypes
W, U = ctypes.WinDLL("wtsapi32"), ctypes.WinDLL("user32"); U.SystemParametersInfoW.argtypes = [wintypes.UINT, wintypes.UINT, ctypes.c_void_p, wintypes.UINT]
def locked():
    p, n = ctypes.c_void_p(), wintypes.DWORD()
    if not W.WTSQuerySessionInformationW(None, 0xFFFFFFFF, 25, ctypes.byref(p), ctypes.byref(n)): return None
    f = ctypes.c_int.from_address(p.value + 16).value; W.WTSFreeMemory(p); return {0: True, 1: False}.get(f)
def saver():
    b = wintypes.BOOL(); return bool(b.value) if U.SystemParametersInfoW(0x72, 0, ctypes.byref(b), 0) else None
def ends(lines):
    # each end of a screen saver that asks for the sign-in: how long both answers were "no" before the lock came, and the longest pause between two readings around it
    s = [x for x in lines if "locked" in x]; o = []
    for i, x in enumerate(s):
        if x["saver"] and x["locked"] is False and i + 1 < len(s):
            t = s[i + 1]["t"]; k = next((y for y in s[i + 1:] if y["locked"] or y["saver"]), None); free = [y for y in s[i + 1:] if y["locked"] is False and y["saver"] is False and (k is None or y["t"] < k["t"])]
            o.append({"t": t, "locked": bool(k and k["locked"]), "open_ms": round(1000 * ((k["t"] if k else lines[-1]["t"]) - free[0]["t"]), 1) if free else 0, "pause_ms": max([5] + [y["pause"] for y in lines if "pause" in y and abs(y["t"] - t) < 1])})
    return o
if __name__ == "__main__":
    ctypes.WinDLL("winmm").timeBeginPeriod(1); K = ctypes.WinDLL("kernel32"); K.GetCurrentProcess.restype = wintypes.HANDLE; K.SetPriorityClass.argtypes = [wintypes.HANDLE, wintypes.DWORD]; K.SetPriorityClass(K.GetCurrentProcess(), 0x80)
    base = time.time() - time.perf_counter(); last = before = None; f = open(sys.argv[1], "a", encoding="utf8", buffering=1); w = lambda **x: f.write(json.dumps(x) + "\n")
    while True:
        t = time.perf_counter(); q = (locked(), saver())
        if before and t - before > .02: w(t=round(base + t, 4), pause=round(1000 * (t - before), 1))
        if q != last: last = q; w(t=round(base + t, 4), locked=q[0], saver=q[1])
        before = t; time.sleep(.005)
