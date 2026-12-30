# TEST ONLY. The other computer: the portable file, driven through its real windows.
import ctypes, glob, hashlib, os, re, subprocess, sys, time
from common import *
from PIL import ImageChops, ImageGrab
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
        if "Remote Desktop" in t or D["id"] in t.replace(" ", "") and "File Transfer" not in t: best = w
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
def press(r): mouse.click(coords=((r.left + r.right) // 2, (r.top + r.bottom) // 2))
def spots(label, side=None, whole=True):
    # where a text stands in our windows. side: the left half of the window for files is this computer, the right half the other one
    o = []
    for w in wins():
        try:
            for c in w.descendants():
                t, q = (c.window_text() or "").strip(), c.rectangle()
                if (t == label if whole else t.startswith(label)) and q.width() > 0 and (side is None or (q.left < 380) == (side == "local")): o.append(q)
        except Exception: pass
    return o
def only(side, name):
    # the search of one side. Its button opens it, and clears and closes it when it is open: then the name goes nowhere and the next round opens it
    for _ in range(3):
        mouse.click(coords=({"local": 304, "remote": 690}[side], 139)); time.sleep(1); typ(name); time.sleep(2); probe(); r = spots(name, side, False)
        if r: return r[0]
def send_file(name, tag):
    # true only if this very file was chosen and "Send" was pressed. Without that a refusal says nothing about it
    r = only("local", name)
    if r: press(r); time.sleep(1); shot(tag + "-selected")
    b = spots("Send")
    if r and b: press(b[0])
    return bool(r and b)
EN, HE = "The computer is locked. Unlock its screen first", "המחשב נעול. פותחים אותו במסך"
def unlock(tag):
    centre(); time.sleep(1); keyboard.send_keys("{SPACE}")
    for k in range(4): time.sleep(5); shot("%s-password-field-%d" % (tag, 5 * k + 5))
    inside = lambda: all(abs(a - b) < 12 for a, b in zip(ImageGrab.grab().convert("RGB").getpixel((900, 150)), (7, 59, 54)))  # the green of our own test window: the desktop is open
    if inside(): print("this computer was not locked"); return False
    typ(D["os"]); time.sleep(1); shot(tag + "-password-typed"); keyboard.send_keys("{ENTER}"); time.sleep(12); shot(tag + "-unlocked")
    if not inside():
        # this runner may show no box for its built-in user: then the "Switch user" button leads to a name and password form
        mouse.click(coords=(83, 717)); time.sleep(8); shot(tag + "-switch-user"); keyboard.send_keys("{ENTER}"); time.sleep(6); shot(tag + "-password-box")
        # the runner first tries its old password by itself and shows "incorrect, OK". After OK the password box is ready
        if not inside(): typ(D["os"]); time.sleep(1); shot(tag + "-password-in-box"); keyboard.send_keys("{ENTER}"); time.sleep(20); shot(tag + "-signed-in")
    return inside()
def option(on):
    # "lock after the session ends" for this computer, as the menu of the session writes it
    kill(); p = os.environ["APPDATA"] + "/RemoteDesk/config/peers/%s.toml" % D["id"]; t = open(p, encoding="utf8").read(); new = "lock_after_session_end = %s" % str(on).lower()
    t = re.sub(r"(?m)^lock_after_session_end\s*=.*$", new, t) if re.search(r"(?m)^lock_after_session_end\s*=", t) else new + "\n" + t; open(p, "w", encoding="utf8").write(t)
def front(files):
    # the window for files, or the one with the screen, of the same running program
    for w in wins():
        t = w.window_text() or ""
        if w.class_name() == "RemoteDeskMultiWindow" and ("File Transfer" in t) == files:
            try: w.maximize(); w.set_focus()
            except Exception as e: print("focus", e)
            time.sleep(2); return True
    return False
def says(): return any(EN in x for x in texts())
def told(wait=8):
    # the window with the reason came up. It is closed again, so that the next one can only be a new one
    t = time.time()
    while not says():
        if time.time() - t > wait: return False
        time.sleep(1)
    for _ in range(3):
        b = spots("Close")
        if b: press(max(b, key=lambda q: q.top)); time.sleep(1.5)
        if not says(): return True
    print("the window with the reason cannot be closed"); return False
def four(tag):
    # write, read, rename and delete, by clicks in the window that is open. "no click" = the thing to click on was not there
    o = {}; row = lambda: spots("rd-keep", "remote", False)
    def ask(kind, *steps):
        for k, step in enumerate(steps):
            r = step()
            if not r: o[kind] = "no click %d" % k; shot("%s-%s-missing" % (tag, kind)); keyboard.send_keys("{ESC}"); return
            press(r[-1]) if r is not True else None; time.sleep(2); probe()
        shot("%s-%s" % (tag, kind)); o[kind] = told()
    def right_click():
        r = row()
        if r: mouse.right_click(coords=((r[0].left + r[0].right) // 2, (r[0].top + r[0].bottom) // 2))
        return bool(r)
    def new_name(): keyboard.send_keys("^a"); typ("rd-keep-new.bin"); return True
    o["write"] = told() if send_file("rd-aft", tag + "-write") else "no click"
    ask("read", row, lambda: spots("Receive"))
    ask("rename", right_click, lambda: spots("Rename"), new_name, lambda: spots("OK"))
    if tag == "open": time.sleep(3); [press(q) for q in spots("Refresh file", "remote")[:1]]; time.sleep(3); probe()
    ask("delete", row, lambda: spots("Delete", "remote"), lambda: spots("OK"))
    return o
def whole(p): return hashlib.sha256(open(p, "rb").read()).hexdigest()[:16] in p
def paste(tag):
    # a folder of this computer, Ctrl+V. What is in it afterwards?
    os.makedirs("C:/rd-paste", exist_ok=True); [os.remove(p) for p in glob.glob("C:/rd-paste/*")]; os.startfile("C:\\rd-paste"); time.sleep(5)
    for w in Desktop(backend="uia").windows():
        if w.class_name() == "CabinetWClass" and "rd-paste" in (w.window_text() or ""):
            w.set_focus(); time.sleep(1); q = w.rectangle(); mouse.click(coords=(q.left + q.width() * 2 // 3, q.top + q.height() * 2 // 3)); time.sleep(1); keyboard.send_keys("^v"); time.sleep(12); break
    else: print("the folder did not open")
    shot(tag); return [p for p in glob.glob("C:/rd-paste/*")]
def key(name): front(False); centre(); time.sleep(1); keyboard.send_keys("{%s}" % name); time.sleep(1)
RULES = []
def cut(on):
    # takes the network away from our program on this computer, in both directions, and gives it back
    if not RULES:
        RULES.extend(p.strip() for p in ps("Get-CimInstance Win32_Process -Filter \"Name='RemoteDesk.exe'\" | % ExecutablePath | sort -Unique").splitlines() if p.strip()); print("firewall", ps("Set-NetFirewallProfile -All -Enabled True -DefaultInboundAction Allow -DefaultOutboundAction Allow; (Get-NetFirewallProfile | % { $_.Name + ' ' + $_.Enabled }) -join ', '"), len(RULES), "programs")
        for p in RULES: [sh('netsh advfirewall firewall add rule name=rdcut dir=%s action=block enable=no program="%s"' % (d, p)) for d in ("in", "out")]
    print("cut", on, sh("netsh advfirewall firewall set rule name=rdcut new enable=%s" % ("yes" if on else "no"))[1], flush=True)
def moving():
    a = ImageGrab.grab((330, 120, 470, 260)).convert("RGB"); time.sleep(1.5); return ImageChops.difference(a, ImageGrab.grab((330, 120, 470, 260)).convert("RGB")).getbbox() is not None
def points():
    # what the security review asks the running file to show while the computer is locked. A click that is refused behind the lock is done again
    # after the screen was opened, without connecting again, and must work then: so "refused" is never "did not arrive"
    screen = ("--connect", D["id"], "--password", D["pw"]); a = first_try(D["pw"]); result("control: the right password is accepted", a == "accepted", a); language("en")
    b = os.urandom(200_000)
    for n, x in (("aft-" + hashlib.sha256(b).hexdigest()[:16], b), ("lockme", b[:1000])): open(os.path.expanduser("~/rd-%s.bin" % n), "wb").write(x)
    files_window(); seen = only("remote", "rd-keep"); shot("points-files"); result("the window for files shows the file of the other computer", bool(seen), "")
    ok = send_file("rd-lockme", "lockme"); time.sleep(25); shut = four("locked"); mine = lambda: glob.glob(os.path.expanduser("~/rd-keep-*"))  # the other computer locks itself 6 seconds after this file arrived
    result("locked, window for files already open: write, read, rename and delete are each refused with the reason", ok and all(v is True for v in shut.values()), shut); result("locked: the file of the other computer did not come over", not mine(), mine())
    subprocess.Popen([EXE, *screen]); time.sleep(25); result("locked: opened from the other side with the Windows password", unlock("points"), "")
    front(True); opened = four("open"); time.sleep(5); got = mine()
    result("control, unlocked, same window without connecting again: none of the four is refused", all(v is False for v in opened.values()), opened); result("control, unlocked, same window without connecting again: the file came over and is identical", bool(got) and all(map(whole, got)), [os.path.basename(p) for p in got])
    # files that are copied there and pasted here
    start(*screen, wait=25); key("F6"); time.sleep(8); p = paste("paste-open"); keyboard.send_keys("{ESC}"); result("control: a file that is copied there can be pasted here", bool(p) and all(map(whole, p)), [os.path.basename(x) for x in p])
    key("F6"); time.sleep(6); ok = menu("Insert lock", "points-lock"); time.sleep(4); p = paste("paste-locked"); t = told(); keyboard.send_keys("{ESC}"); result("locked: a file that was copied before the lock is not pasted, and the reason is shown", ok and not p and t, "lock asked: %s, files: %s, reason: %s" % (ok, len(p), t))
    n = 0
    for _ in range(8):
        time.sleep(5)
        if says(): n += 1; told()
    result("locked: the reason does not come up again by itself", n == 0, "%d times in 40 seconds" % n)
    front(False); result("locked again: opened with the Windows password", unlock("paste"), ""); key("F6"); time.sleep(8); p = paste("paste-again"); keyboard.send_keys("{ESC}"); result("control, unlocked, same session: the file can be pasted again", bool(p) and all(map(whole, p)), [os.path.basename(x) for x in p])
    # the network goes away in the middle of a moving picture
    option(True); start(*screen, wait=25); cut(False); key("F5"); time.sleep(3); a = moving(); key("F4"); cut(True); time.sleep(5); b = moving(); shot("cut"); result("control: the picture moved, and stood still once the network was cut", a and not b, "moved before: %s, after: %s" % (a, b))
    time.sleep(60); cut(False); kill()
    start("--file-transfer", D["id"], "--password", "wrong-" + D["pw"][:4], wait=7); a = state(25); s = " ".join(texts()); R["wrong"] += a == "wrong"; save_refused(); shot("locked-wrong"); result("locked: a wrong password is refused as wrong and is told nothing about the lock", a == "wrong" and EN not in s, a)
    option(False); start(*screen, wait=25); result("after the cut: the computer was locked and opened with the Windows password", unlock("cut"), "")
    option(True); start(*screen, wait=25); key("F5"); key("F3"); cut(True); time.sleep(5); cut(False); time.sleep(20); shot("short-cut"); centre(.8); time.sleep(1); typ("back after five"); time.sleep(25); key("F2"); key("F11"); time.sleep(1); kill(); time.sleep(12)
    option(False); start(*screen, wait=25); result("after an ordinary end: the computer was locked and opened with the Windows password", unlock("end"), "")
    # a screen saver that asks for the sign-in. Whether it ran, and what the service answered, is known on the other computer
    key("F1"); kill(); time.sleep(50); files_window(); s = dump("saver-files"); shot("saver-files"); result("screen saver: what the window for files says", None, s[:14]); start(*screen, wait=25); shot("saver"); print("opened after the screen saver:", unlock("saver"))
if len(sys.argv) > 1:
    {"limit_a": limit_a, "limit_b": limit_b, "restart_a": restart_a, "restart_b": restart_b, "points": points}[sys.argv[1]](); kill(); print("failed checks:", FAILED); sys.exit(0)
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
    files_window(); print("first file chosen:", send_file("rd-mid", "middle")); time.sleep(120); shot("middle-sent"); chosen = send_file("rd-nxt", "next"); time.sleep(3); s = dump("middle-next"); shot("next-refused")
    result("locked in the middle of a series: the next file is refused and says why", chosen and any(EN in x for x in s), "chosen by its name: %s; %s" % (chosen, s[-14:]))
    start("--connect", D["id"], "--password", D["pw"], wait=25); result("opened again after the lock in the middle", unlock("again"), "")
kill(); open("out/client-log.txt", "w", encoding="utf8").write("\n".join(l for l in clog().splitlines() if re.search(r"relay|direct|punch|connected|password|login|error", l, re.I)).replace(D["id"], "<id>").replace(D["pw"], "***"))
print("failed checks:", FAILED)
