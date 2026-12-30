# TEST ONLY. The other computer: the portable file, driven through its real windows.
import ctypes, glob, os, re, subprocess, sys, time
from common import *
from PIL import ImageGrab
from pywinauto import Desktop, mouse, keyboard
import pyperclip
ctypes.windll.user32.SetProcessDPIAware()
EXE = os.path.abspath("exe/RemoteDesk.exe"); N = [0]; WHO = os.environ.get("WHO", "limit" if len(sys.argv) > 1 else "win"); D = unseal(WHO)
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
    c = pyperclip.paste(); result(tag + ": copy from the remote computer back, the text of this session", "%s Hello123" % tag in c and "שלום עולם %s" % tag in c, repr(c[-80:]))
    keyboard.send_keys("{END}{ENTER}")
def find(label):
    for w in wins():
        try:
            for c in w.descendants():
                if (c.window_text() or "").strip() == label: return c.rectangle()
        except Exception: pass
def click_on(label):
    r = find(label)
    if r: mouse.click(coords=((r.left + r.right) // 2, (r.top + r.bottom) // 2))
    return bool(r)
R = {"wrong": 0, "minute": 0, "total": 0}
def state(wait=15):
    # what the other computer answered, read from the window
    t = time.time(); texts()
    while time.time() - t < wait:
        s = " ".join(texts())
        if "Wrong password" in s: return "wrong"
        if "1 minute later" in s: return "minute"
        if "Too many wrong" in s: return "total"
        # the session toolbar exists only after a successful login. Look twice: a refusal can arrive a moment later
        if re.search("(Show|Hide) toolbar", s) and not re.search("Login error|Password required|Wrong", s):
            time.sleep(3); s = " ".join(texts())
            if re.search("(Show|Hide) toolbar", s) and not re.search("Login error|Password required|Wrong|1 minute later|Too many", s): return "accepted"
        time.sleep(.4)
    return "unknown"
def first_try(pw):
    start("--connect", D["id"], "--password", pw, wait=7); a = state(25)
    if a in R: R[a] += 1
    return a
def next_try(pw):
    # the same window again: Retry, type, OK
    if not click_on("Retry"): return "unknown"
    for _ in range(20):
        time.sleep(.3); ok = find("OK")
        if ok: break
    else: return "unknown"
    mouse.click(coords=((ok.left + ok.right) // 2 - 86, (ok.top + ok.bottom) // 2 - 101)); time.sleep(.3); typ(pw); keyboard.send_keys("{ENTER}"); time.sleep(.8)
    a = state(10)
    if a in R: R[a] += 1
    return a
def save_refused():
    import json; os.makedirs("done", exist_ok=True); json.dump(R, open("done/refused.json", "w"))
def limit_a():
    a = first_try(D["pw"]); result("control: the right password is not reported as refused", a == "accepted", a)
    total, blocked_after, t = 0, None, time.time()
    while time.time() - t < 900:
        while time.gmtime().tm_sec > 3: time.sleep(.5)
        m, a = time.gmtime().tm_min, first_try("Bad%dx" % total); n = 0
        while a == "wrong":
            n += 1; total += 1
            if time.gmtime().tm_min != m and n > 1: break
            a = next_try("Bad%dx" % total)
        print("minute", m, "wrong tries", n, "then", a, "total", total, flush=True); shot("limit-%s" % a)
        if a == "minute" and blocked_after is None:
            blocked_after = n; result("limit in one minute", n <= 8, "blocked after %d wrong passwords in the same minute" % n)
        if a == "total": break
    result("limit in total", a == "total" and total <= 32, "blocked after %d wrong passwords, answer: %s" % (total, a))
    time.sleep(65); a = first_try(D["pw"]); shot("limit-right-password"); result("after the total limit even the right password is refused", a == "total", a); save_refused()
def limit_b():
    time.sleep(75); a = first_try(D["pw"]); shot("limit-after-restart"); result("right password works again after the service restarted", a == "accepted", a); save_refused()
def menu(label, tag):
    # right click on the session tab opens the actions menu
    r = remote_rect()
    if r is None: return False
    mouse.right_click(coords=(r.left + 90, r.top + 16)); time.sleep(2); probe(); shot(tag + "-menu")
    for w in wins():
        for c in w.descendants():
            if (c.window_text() or "").strip() == label:
                q = c.rectangle(); mouse.click(coords=((q.left + q.right) // 2, (q.top + q.bottom) // 2)); return True
    print("menu items:", dump(tag + "-menu")[:60]); return False
def restart_a():
    a = first_try(D["pw"]); shot("before-restart"); result("connected before the restart", a == "accepted", a); kill()
    if a != "accepted": sys.exit(1)
    os.makedirs("ready", exist_ok=True); open("ready/x", "w").write("ok")
def back_after(limit, need_gone):
    t, gone = time.time(), None
    while time.time() - t < limit:
        a = first_try(D["pw"]); s = " ".join(texts())[:200].replace(D["id"], "<id>").replace("\n", " "); n = int(time.time() - t); print("after %ds: %s | %s" % (n, a, s), flush=True)
        if a != "accepted" and gone is None: gone = n; shot("offline")
        if a == "accepted" and (gone is not None or not need_gone): return n, gone
        time.sleep(8)
    shot("never-back"); return None, gone
def restart_b():
    time.sleep(45); n, _ = back_after(420, False); shot("nobody-signed-in"); result("reachable after the user was signed out", n is not None, "after %ss" % n)
    if n is None: return
    centre(); time.sleep(1); keyboard.send_keys("{SPACE}"); time.sleep(10); shot("sign-in-screen"); typ(D["os"]); time.sleep(1); shot("sign-in-typed"); keyboard.send_keys("{ENTER}"); time.sleep(25); shot("sign-in-1")
    keyboard.send_keys("{ENTER}"); time.sleep(8); shot("sign-in-again"); typ(D["os"]); time.sleep(1); keyboard.send_keys("{ENTER}"); time.sleep(45); shot("signed-in")
    ok = menu("Restart remote device", "restart"); time.sleep(3); texts(); time.sleep(1); shot("restart-question"); c = click_on("OK"); time.sleep(5); shot("restart-asked"); print("restart menu", ok, "confirmed", c)
    n, gone = back_after(900, True); shot("after-restart"); result("computer went away during the restart", gone is not None, "after %ss" % gone); result("reachable again after a real restart", n is not None, "after %ss" % n)
def centre(y=.5):
    r = remote_rect(); mouse.click(coords=(r.left + r.width() // 2, r.top + int(r.height() * y)))
if len(sys.argv) > 1:
    {"limit_a": limit_a, "limit_b": limit_b, "restart_a": restart_a, "restart_b": restart_b}[sys.argv[1]](); kill(); print("failed checks:", FAILED); sys.exit(0)
import hashlib
b = os.urandom(3_000_000); mine = "rd-send-%s.bin" % hashlib.sha256(b).hexdigest()[:16]; open(os.path.expanduser("~/" + mine), "wb").write(b)
start(wait=25); shot("main"); s = dump("main"); result("portable window opens", bool(s), s[:25])
result("portable does not push an installation", not [x for x in s if re.search(r"\binstall", x, re.I)], "")
a = first_try("wrong-" + D["pw"][:4]); shot("wrong"); result("wrong password refused", a == "wrong", a)
a = first_try(D["pw"]); result("control: the right password is not reported as refused", a == "accepted", a); save_refused()
start("--connect", D["id"], "--password", D["pw"], wait=25); drive("auto")
print("\n".join(l for l in clog().splitlines() if re.search(r"relay|direct|punch|connected", l, re.I))[-3000:].replace(D["id"], "<id>"))
ok = menu("Insert Ctrl + Alt + Del", "sas"); time.sleep(5); shot("sas-after"); result("Ctrl+Alt+Del menu item clicked", ok, "")
if ok: keyboard.send_keys("{ESC}"); time.sleep(4); shot("sas-escaped")
start("--connect", D["id"], "--password", D["pw"], "--relay", wait=25); drive("relay")
keyboard.send_keys("{F9}")
# the first sign-in of the second administrator takes a while, on the Windows 11 computer longer. Alt+Y is the "Yes" of the prompt
for k in range(3): time.sleep(45 if WHO == "win11" else 30); shot("uac-prompt-%d" % k); keyboard.send_keys("%y"); time.sleep(10); shot("uac-after-%d" % k)
start("--file-transfer", D["id"], "--password", D["pw"], wait=25)
for w in wins():
    if "File Transfer" in (w.window_text() or "") or D["id"] in (w.window_text() or "").replace(" ", ""):
        try: w.maximize(); w.set_focus()
        except Exception as e: print(e)
time.sleep(3)
mouse.click(coords=(304, 139)); time.sleep(2); typ("rd-send"); time.sleep(2); shot("files-filter")
mouse.click(coords=(110, 253)); time.sleep(1); shot("files-selected"); mouse.click(coords=(317, 192)); time.sleep(12); shot("files-sent")
mouse.click(coords=(690, 139)); time.sleep(2); typ("rd-recv"); time.sleep(2); mouse.click(coords=(494, 253)); time.sleep(1); shot("files-remote")
mouse.click(coords=(461, 192)); time.sleep(12); shot("files-received"); s = dump("files")
got = glob.glob(os.path.expanduser("~/rd-recv-*.bin")); same = [hashlib.sha256(open(p, "rb").read()).hexdigest()[:16] in p for p in got]
result("file fetched from the remote computer is identical", bool(got) and all(same), [os.path.basename(p) for p in got])
def language(code):
    kill(); p = os.environ["APPDATA"] + "/RemoteDesk/config/RemoteDesk_local.toml"; s = open(p, encoding="utf8").read() if os.path.exists(p) else ""; new = "lang = '%s'" % code
    s = re.sub(r"(?m)^lang\s*=.*$", new, s) if re.search(r"(?m)^lang\s*=", s) else s.replace("[options]", "[options]\n" + new) if "[options]" in s else s + "\n[options]\n" + new + "\n"; open(p, "w", encoding="utf8").write(s)
def files_window(wait=25):
    start("--file-transfer", D["id"], "--password", D["pw"], wait=wait)
    for w in wins():
        if "File Transfer" in (w.window_text() or "") or D["id"] in (w.window_text() or "").replace(" ", ""):
            try: w.maximize(); w.set_focus()
            except Exception as e: print(e)
    time.sleep(3)
def send_file(name, tag):
    # the filter of our own side, the first line, the button "send"
    mouse.click(coords=(304, 139)); time.sleep(1); keyboard.send_keys("^a"); typ(name); time.sleep(2); mouse.click(coords=(110, 253)); time.sleep(1); shot(tag + "-selected"); mouse.click(coords=(317, 192))
EN, HE = "The computer is locked. Unlock its screen first", "המחשב נעול. פותחים אותו במסך"
def unlock(tag):
    centre(); time.sleep(1); keyboard.send_keys("{SPACE}")
    for k in range(4): time.sleep(5); shot("%s-password-field-%d" % (tag, 5 * k + 5))
    typ(D["os"]); time.sleep(1); shot(tag + "-password-typed"); keyboard.send_keys("{ENTER}"); time.sleep(12); shot(tag + "-unlocked")
    inside = lambda: all(abs(a - b) < 12 for a, b in zip(ImageGrab.grab().convert("RGB").getpixel((900, 150)), (7, 59, 54)))  # the green of our own test window: the desktop is open
    if not inside():
        # this runner may show no box for its built-in user: then the "Switch user" button leads to a name and password form
        mouse.click(coords=(83, 717)); time.sleep(8); shot(tag + "-switch-user"); keyboard.send_keys("{ENTER}"); time.sleep(6); shot(tag + "-password-box")
        # the runner first tries its old password by itself and shows "incorrect, OK". After OK the password box is ready
        if not inside(): typ(D["os"]); time.sleep(1); shot(tag + "-password-in-box"); keyboard.send_keys("{ENTER}"); time.sleep(20); shot(tag + "-signed-in")
    return inside()
start("--connect", D["id"], "--password", D["pw"], wait=25); ok = menu("Insert lock", "lock"); time.sleep(6); shot("lock-after"); result("lock menu item clicked", ok, "")
if ok:
    # RD-13: no files behind the lock, and the other side reads why. The picture still comes
    for code, text in (("en", EN), ("he", HE)):
        language(code); files_window(); s = dump("locked-files-" + code); shot("locked-files-" + code)
        result("locked: a connection for files is refused and says why (%s)" % code, any(text in x for x in s) and not any("rd-recv" in x for x in s), s[:14])
    language("en"); pyperclip.copy("mine"); start("--connect", D["id"], "--password", D["pw"], wait=40); shot("lock-new-connection"); result("new connection to a locked computer", remote_rect() is not None, "")
    c = pyperclip.paste(); result("locked: text that is copied on the computer does not come over", c == "mine", repr(c[:60]))
    result("locked computer opened from the other side with the Windows password", unlock("lock"), "")
    # locked in the middle: the computer locks itself as soon as the first bytes of this file arrive there
    a, b = os.urandom(80_000_000), os.urandom(200_000); kill()
    mid, nxt = ("rd-%s-%s.bin" % (n, hashlib.sha256(x).hexdigest()[:16]) for n, x in (("mid", a), ("nxt", b)))
    for n, x in ((mid, a), (nxt, b)): open(os.path.expanduser("~/" + n), "wb").write(x)
    files_window(); send_file("rd-mid", "middle"); time.sleep(120); shot("middle-sent"); send_file("rd-nxt", "next"); time.sleep(3); s = dump("middle-next"); shot("next-refused")
    result("locked in the middle of a series: the next file is refused and says why", any(EN in x for x in s), s[-14:])
    start("--connect", D["id"], "--password", D["pw"], wait=25); result("opened again after the lock in the middle", unlock("again"), "")
kill(); open("out/client-log.txt", "w", encoding="utf8").write("\n".join(l for l in clog().splitlines() if re.search(r"relay|direct|punch|connected|password|login|error", l, re.I)).replace(D["id"], "<id>").replace(D["pw"], "***"))
print("failed checks:", FAILED)
