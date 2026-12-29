# TEST ONLY. The other computer: the portable file, driven through its real windows.
import ctypes, glob, os, re, subprocess, sys, time
from common import *
from PIL import ImageGrab
from pywinauto import Desktop, mouse, keyboard
import pyperclip
ctypes.windll.user32.SetProcessDPIAware()
EXE = os.path.abspath("exe/RemoteDesk.exe"); N = [0]; D = unseal("win")
os.makedirs("out/screens", exist_ok=True)
def shot(name): N[0] += 1; ImageGrab.grab().save("out/screens/c%02d-%s.png" % (N[0], name))
def wins():
    r = []
    for w in Desktop(backend="uia").windows():
        try:
            if w.class_name().startswith("FLUTTER") or "RemoteDesk" in (w.window_text() or ""): r.append(w)
        except Exception: pass
    return r
def texts():
    o = []
    for w in wins():
        try:
            for c in w.descendants():
                s = (c.window_text() or "").strip()
                if s and s not in o: o.append(s)
        except Exception: pass
    return o
def typ(s):
    # real key events with scan codes, like a physical keyboard
    U = ctypes.windll.user32
    for ch in s:
        k = U.VkKeyScanW(ord(ch)); vk, sh_ = k & 255, k >> 8 & 1
        if sh_: U.keybd_event(0x10, 0x2A, 0, 0); time.sleep(.03)
        U.keybd_event(vk, U.MapVirtualKeyW(vk, 0), 0, 0); time.sleep(.03); U.keybd_event(vk, U.MapVirtualKeyW(vk, 0), 2, 0); time.sleep(.03)
        if sh_: U.keybd_event(0x10, 0x2A, 2, 0)
        time.sleep(.05)
def probe(): texts(); time.sleep(1.5); return texts()
def dump(name):
    s = probe(); open("out/ui-%s.txt" % name, "w", encoding="utf8").write("\n".join(s).replace(D["pw"], "***")); return s
def kill(): sh("taskkill /F /IM RemoteDesk.exe"); time.sleep(2)
def start(*a, wait=20):
    kill(); subprocess.Popen([EXE, *a]); time.sleep(wait)
def remote_rect():
    best = None
    for w in wins():
        t = w.window_text() or ""
        print("window:", w.class_name(), t.replace(D["id"], "<id>"), w.rectangle())
        if "Remote Desktop" in t or D["id"] in t.replace(" ", ""): best = w
    if best is None: return None
    try: best.maximize(); best.set_focus()
    except Exception as e: print("focus", e)
    time.sleep(3); r = best.rectangle(); return r
def clog():
    return "".join(open(p, encoding="utf8", errors="replace").read() for p in glob.glob(os.environ["APPDATA"] + "/RemoteDesk/log/**/*.log", recursive=True))
def drive(tag):
    r = remote_rect(); shot(tag + "-session"); dump(tag)
    if r is None: result(tag + ": session window", False, "no session window"); return
    result(tag + ": session window", True, str(r)); w, h = r.width(), r.height(); cx = r.left + w // 2
    for y in (.30, .35): mouse.click(coords=(cx, r.top + int(h * y))); time.sleep(1)
    mouse.click(coords=(cx, r.top + int(h * .80))); time.sleep(1)
    typ("%s Hello123" % tag); keyboard.send_keys("{ENTER}{F8}"); time.sleep(1); typ("akuo gucs"); keyboard.send_keys("{F7}{ENTER}"); time.sleep(2); shot(tag + "-typed")
    pyperclip.copy("שלום עולם %s" % tag); time.sleep(2); keyboard.send_keys("^v"); time.sleep(3); shot(tag + "-pasted")
    keyboard.send_keys("^a"); time.sleep(.5); keyboard.send_keys("^c"); time.sleep(3)
    c = pyperclip.paste(); result(tag + ": copy from the remote computer back", "Hello123" in c and "שלום" in c, repr(c[:80]))
    keyboard.send_keys("{END}{ENTER}")
def menu(label, tag):
    # right click on the session tab opens the actions menu
    r = remote_rect()
    if r is None: return False
    mouse.right_click(coords=(r.left + 90, r.top + 16)); time.sleep(2); shot(tag + "-menu")
    for w in wins():
        for c in w.descendants():
            if (c.window_text() or "").strip() == label:
                q = c.rectangle(); mouse.click(coords=((q.left + q.right) // 2, (q.top + q.bottom) // 2)); return True
    print("menu items:", dump(tag + "-menu")[:60]); return False
def centre(y=.5):
    r = remote_rect(); mouse.click(coords=(r.left + r.width() // 2, r.top + int(r.height() * y)))
start(wait=25); shot("main"); s = dump("main"); result("portable window opens", bool(s), s[:25])
result("portable does not push an installation", not [x for x in s if re.search(r"\binstall", x, re.I)], "")
start("--connect", D["id"], "--password", "wrong-" + D["pw"][:4], wait=22); shot("wrong"); s = dump("wrong")
result("wrong password refused", any("Wrong Password" in x or "wrong password" in x.lower() for x in s), [x for x in s if "assword" in x][:5])
start("--connect", D["id"], "--password", D["pw"], wait=25); drive("auto")
print("\n".join(l for l in clog().splitlines() if re.search(r"relay|direct|punch|connected", l, re.I))[-3000:].replace(D["id"], "<id>"))
ok = menu("Insert Ctrl + Alt + Del", "sas"); time.sleep(5); shot("sas-after"); result("Ctrl+Alt+Del menu item clicked", ok, "")
if ok: keyboard.send_keys("{ESC}"); time.sleep(4); shot("sas-escaped")
start("--connect", D["id"], "--password", D["pw"], "--relay", wait=25); drive("relay")
start("--file-transfer", D["id"], "--password", D["pw"], wait=25)
for w in wins():
    if "File Transfer" in (w.window_text() or "") or D["id"] in (w.window_text() or "").replace(" ", ""):
        try: w.maximize(); w.set_focus()
        except Exception as e: print(e)
time.sleep(3)
import hashlib
b = os.urandom(3_000_000); mine = "rd-send-%s.bin" % hashlib.sha256(b).hexdigest()[:16]; open(os.path.expanduser("~/" + mine), "wb").write(b)
mouse.click(coords=(304, 139)); time.sleep(2); typ("rd-send"); time.sleep(2); shot("files-filter")
mouse.click(coords=(110, 253)); time.sleep(1); shot("files-selected"); mouse.click(coords=(317, 192)); time.sleep(12); shot("files-sent")
mouse.click(coords=(690, 139)); time.sleep(2); typ("rd-recv"); time.sleep(2); mouse.click(coords=(494, 253)); time.sleep(1); shot("files-remote")
mouse.click(coords=(461, 192)); time.sleep(12); shot("files-received"); s = dump("files")
got = glob.glob(os.path.expanduser("~/rd-recv-*.bin")); same = [hashlib.sha256(open(p, "rb").read()).hexdigest()[:16] in p for p in got]
result("file fetched from the remote computer is identical", bool(got) and all(same), [os.path.basename(p) for p in got])
seen = None
start("--connect", D["id"], "--password", "bad0", wait=15); probe()
while time.gmtime().tm_sec > 2: time.sleep(.5)
for i in range(1, 13):
    mouse.click(coords=(605, 442)); time.sleep(1.2); typ("bad%d" % i); keyboard.send_keys("{ENTER}"); time.sleep(2); s = texts(); shot("try%d" % i); m = [x for x in s if re.search(r"1 minute|Too many", x)]
    print("try", i, m or [x for x in s if "assword" in x][:2])
    if m: seen = i; shot("limited"); break
result("repeated wrong passwords are limited", seen is not None, "after %s more tries" % seen)
if seen:
    start("--connect", D["id"], "--password", D["pw"], wait=20); s = texts(); shot("limited-right"); result("right password during the wait", None, [x for x in s if "minute" in x][:2] or "accepted")
    time.sleep(65); start("--connect", D["id"], "--password", D["pw"], wait=22); shot("after-wait"); result("right password works after the wait", remote_rect() is not None and not [x for x in texts() if "minute" in x], "")
start("--connect", D["id"], "--password", D["pw"], wait=25); ok = menu("Insert lock", "lock"); time.sleep(6); shot("lock-after"); result("lock menu item clicked", ok, "")
if ok:
    start("--connect", D["id"], "--password", D["pw"], wait=25); shot("lock-new-connection"); result("new connection to a locked computer", remote_rect() is not None, "")
    centre(); time.sleep(1); keyboard.send_keys("{SPACE}"); time.sleep(5); shot("lock-password-field")
    typ(D["os"]); keyboard.send_keys("{ENTER}"); time.sleep(10); shot("lock-unlocked")
kill(); open("out/client-log.txt", "w", encoding="utf8").write("\n".join(l for l in clog().splitlines() if re.search(r"relay|direct|punch|connected|password|login|error", l, re.I)).replace(D["id"], "<id>").replace(D["pw"], "***"))
print("failed checks:", FAILED)
