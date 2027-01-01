# TEST ONLY. What the short pair asks Windows and the program on the controlled computer itself: two questions, and a small client that asks for files or for a terminal.
# The small client uses the "direct access" of the program (off as shipped, switched on for this test), the right ID and the right password. It asks, notes the answer and hangs up
import ctypes, hashlib, secrets, socket, subprocess, threading, time
from ctypes import wintypes
from states import locked, saver
PORT, VERSION = 21118, b"1.5.5"; ctypes.WinDLL("winmm").timeBeginPeriod(1)
def look(): return locked(), saver()  # in this order: after "no saver" and before "not locked" of the next reading both hold
def touch(way):
    # ends the saver at the computer. Second way, if the first does not: its program is ended
    if way: subprocess.Popen(["taskkill", "/F", "/IM", "scrnsave.scr"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); return
    def go():
        U = ctypes.WinDLL("user32", use_last_error=True); U.OpenInputDesktop.restype = wintypes.HANDLE; U.SetThreadDesktop.argtypes = [wintypes.HANDLE]
        h = U.OpenInputDesktop(0, False, 0x1FF) or U.OpenInputDesktop(0, False, 0x81); print("touch: desktop opened %s, entered %s" % (bool(h), bool(h and U.SetThreadDesktop(h))), flush=True)
        for k in range(8): U.mouse_event(1, 30 if k % 2 else -40, 25, 0, 0); time.sleep(.02)
        U.keybd_event(0x10, 0x2A, 0, 0); U.keybd_event(0x10, 0x2A, 2, 0)
    threading.Thread(target=go, daemon=True).start()
# the messages of the program, by hand: message.proto of the same commit. Checked against a real protobuf reader in the local checks
def num(n):
    o = b""
    while n > 127: o += bytes([n & 127 | 128]); n >>= 7
    return o + bytes([n])
def part(n, b): return num(n << 3 | 2) + num(len(b)) + b
def parts(b):
    i = 0; o = []
    def n():
        nonlocal i
        v = s = 0
        while True:
            c = b[i]; i += 1; v |= (c & 127) << s; s += 7
            if c < 128: return v
    while i < len(b):
        t = n(); k = t & 7
        if k == 0: v = n()
        else: z = {1: 8, 5: 4}[k] if k != 2 else n(); v = b[i:i + z]; i += z
        o.append((t >> 3, v))
    return o
def framed(b): n = len(b); k = 1 if n <= 0x3F else 2 if n <= 0x3FFF else 3 if n <= 0x3FFFFF else 4; return (n << 2 | k - 1).to_bytes(k, "little") + b
HASH, LOGIN, ANSWER, PICTURE, MOUSE = 9, 7, 8, 6, 10
def request(kind, d, salt, challenge):
    proof = hashlib.sha256(hashlib.sha256(d["pw"].encode() + salt).digest() + challenge).digest()
    what = {"files": part(7, part(1, b"C:\\Users\\Public")), "terminal": part(16, b""), "screen": b""}[kind]
    return part(LOGIN, part(1, d["id"].encode()) + part(2, proof) + part(4, b"short") + part(5, b"small client") + what + num(10 << 3) + num(secrets.randbits(62)) + part(11, VERSION) + part(13, b"Windows"))
class Line:
    # one connection, opened and not signed in yet
    def __init__(s, port=None): s.s = socket.create_connection(("127.0.0.1", port or PORT), 3); s.s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1); s.s.settimeout(4); s.b = b""; h = dict(parts(s.until(HASH))); s.salt, s.challenge = h.get(1, b""), h.get(2, b"")
    def need(s, n):
        while len(s.b) < n:
            x = s.s.recv(65536)
            if not x: raise EOFError("hung up")
            s.b += x
    def message(s): s.need(1); k = (s.b[0] & 3) + 1; s.need(k); n = int.from_bytes(s.b[:k], "little") >> 2; s.need(k + n); m, s.b = s.b[k:k + n], s.b[k + n:]; return parts(m)
    def until(s, want):
        while True:
            for n, v in s.message():
                if n == want: return v
    def close(s): s.s.close()
def stand_open():
    try: return Line()
    except Exception as e: print("no connection to stand open:", type(e).__name__, e, flush=True)
def ask(kind, d, line=None):
    # returns what the program answered: "let in", or its own words. After "let in": the numbers of the messages that came within 0.3 s (18 = the list of a folder)
    try:
        line = line or Line(); line.s.sendall(framed(request(kind, d, line.salt, line.challenge))); a = dict(parts(line.until(ANSWER)))
        if 2 not in a: return a.get(1, b"no words").decode("utf8", "replace"), []
        more = []; line.s.settimeout(.3)
        try:
            for _ in range(20): more += [n for n, _ in line.message()]
        except Exception: pass
        return "let in", more
    except Exception as e: return "no answer: %s %s" % (type(e).__name__, e), []
    finally:
        if line: line.close()
class Screen(Line):
    # a connection for the screen. said: what the program answered. pictures: how many have come
    def __init__(s, d, line=None):
        if line: s.__dict__.update(line.__dict__)
        else: super().__init__()
        s.pictures = 0; s.s.sendall(framed(request("screen", d, s.salt, s.challenge))); a = dict(parts(s.until(ANSWER))); s.said = "let in" if 2 in a else a.get(1, b"no words").decode("utf8", "replace")
    def listen(s, seconds):
        # takes what comes in this time. False: the program hung up
        end = time.perf_counter() + seconds
        while time.perf_counter() < end:
            s.s.settimeout(max(end - time.perf_counter(), .005))
            try: m = s.message()
            except TimeoutError: return True  # what came so far stays in s.b
            except (EOFError, OSError): return False
            s.pictures += sum(n == PICTURE for n, _ in m)
        return True
    def click(s, x, y):
        # move, press, let go, as the window of the program sends it
        signed = lambda n: num(n * 2 if n >= 0 else -n * 2 - 1); at = num(2 << 3) + signed(x) + num(3 << 3) + signed(y)
        for what in (0, 1 << 3 | 1, 1 << 3 | 2): s.s.sendall(framed(part(MOUSE, num(1 << 3) + num(what) + at)))
def open_screen(d, line=None):
    try: return Screen(d, line)
    except Exception as e: print("no connection for the screen:", type(e).__name__, e, flush=True)
def may_stop_programs_of_the_system():
    # the right of an administrator to do so has to be switched on first
    A, K = ctypes.WinDLL("advapi32", use_last_error=True), ctypes.WinDLL("kernel32", use_last_error=True); K.GetCurrentProcess.restype = wintypes.HANDLE
    class Right(ctypes.Structure): _fields_ = [("n", wintypes.DWORD), ("low", wintypes.DWORD), ("high", wintypes.LONG), ("on", wintypes.DWORD)]
    r, h = Right(1, 0, 0, 2), wintypes.HANDLE(); A.OpenProcessToken.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.c_void_p]; A.LookupPrivilegeValueW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR, ctypes.c_void_p]
    A.AdjustTokenPrivileges.argtypes = [wintypes.HANDLE, wintypes.BOOL, ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p, ctypes.c_void_p]
    return bool(A.OpenProcessToken(K.GetCurrentProcess(), 0x28, ctypes.byref(h)) and A.LookupPrivilegeValueW(None, "SeDebugPrivilege", ctypes.addressof(r) + 4) and A.AdjustTokenPrivileges(h, False, ctypes.byref(r), 0, None, None)) and ctypes.get_last_error() == 0
def stand_still(pid, seconds, meanwhile=lambda: None):
    # one program stands still for so long, as on a computer that is busy beyond measure. Returns how long it really was, in seconds, and the moment in which it went on
    K, N = ctypes.WinDLL("kernel32", use_last_error=True), ctypes.WinDLL("ntdll"); K.OpenProcess.restype = wintypes.HANDLE; h = wintypes.HANDLE(K.OpenProcess(0x0800, False, int(pid)))
    if not h: raise OSError("no right to stop the program: %d" % ctypes.get_last_error())
    t = time.time(); a = N.NtSuspendProcess(h)
    try: meanwhile(); time.sleep(max(0, seconds - (time.time() - t)))
    finally: b = N.NtResumeProcess(h)
    if a or b: raise OSError("it did not stand still: %s %s" % (a, b))
    return time.time() - t, time.time()
