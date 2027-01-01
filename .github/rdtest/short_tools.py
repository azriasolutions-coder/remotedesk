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
HASH, LOGIN, ANSWER = 9, 7, 8
def request(kind, d, salt, challenge):
    proof = hashlib.sha256(hashlib.sha256(d["pw"].encode() + salt).digest() + challenge).digest()
    what = part(7, part(1, b"C:\\Users\\Public")) if kind == "files" else part(16, b"")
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
