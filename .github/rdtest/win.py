# TEST ONLY. The other computer: the portable file, driven through its real windows.
import ctypes, glob, hashlib, json, os, re, subprocess, sys, time
from common import *
from PIL import ImageChops, ImageGrab
from pywinauto import Desktop, mouse, keyboard
import pyperclip
ctypes.windll.user32.SetProcessDPIAware()
EXE = os.path.abspath("exe/RemoteDesk.exe"); N = [0]; WHO = os.environ.get("WHO", "limit" if len(sys.argv) > 1 else "win"); D = unseal(WHO)
os.makedirs("out/screens", exist_ok=True); os.makedirs("done", exist_ok=True); STEPS["file"] = "done/steps.json"
def shot(name):
    if name.startswith("-"): return  # one of many alike
    N[0] += 1; ImageGrab.grab().save("out/screens/c%02d-%s.png" % (N[0], name))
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
        try: read(w, o)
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
    s = probe(); open("out/ui-%s.txt" % name, "w", encoding="utf8").write(without_secrets("\n".join(s))); return s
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
def on_screen(q): x, y = (q.left + q.right) // 2, (q.top + q.bottom) // 2; return q.width() > 0 and 0 < x < 1024 and 0 < y < 726  # below that lies the task bar: a click for a row further down opened Firefox and Paint on 31.12
def spots(label, side=None, whole=True):
    # where a text stands in our windows. side: the left half of the window for files is this computer, the right half the other one
    o = []
    for w in wins():
        try:
            for c in w.descendants():
                t, q = (c.window_text() or "").strip(), c.rectangle()
                if (t == label if whole else t.startswith(label)) and on_screen(q) and (side is None or (q.left < 380) == (side == "local")): o.append(q)
        except Exception: pass
    return o
def rows(name, side): return [q for q in spots(name, side, False) if q.top > 230 and q.bottom < 706]  # the list itself, not the field of the search above it
def only(side, name):
    # the search of one side, opened anew. "Clear" stands there only while it is open: without it the name would go nowhere
    x = {"local": 304, "remote": 690}[side]
    for _ in range(3):
        if spots("Clear", side): mouse.click(coords=(x, 139)); time.sleep(1)
        mouse.click(coords=(x, 139)); time.sleep(1); probe()
        if not spots("Clear", side): continue
        typ(name); time.sleep(2); probe(); r = rows(name, side)
        if r: return r[0]
def send_file(name, tag):
    # true only if this very file was chosen and "Send" was pressed. Without that a refusal says nothing about it
    r = only("local", name)
    if r: press(r); time.sleep(1); shot(tag + "-selected")
    b = spots("Send")
    if r and b: press(b[0])
    return bool(r and b)
EN, HE = "The computer is locked. Unlock its screen first", "המחשב נעול. פותחים אותו במסך"
def inside(): return all(abs(a - b) < 12 for a, b in zip(ImageGrab.grab().convert("RGB").getpixel((900, 150)), (7, 59, 54)))  # the green of our own test window: the desktop is open
def unlock(tag):
    if says(): told()  # the reason would lie over the page where the password goes
    centre(); time.sleep(1); keyboard.send_keys("{SPACE}")
    for k in range(4): time.sleep(5); shot("%s-password-field-%d" % (tag, 5 * k + 5))
    if inside(): print("this computer was not locked"); return False
    keyboard.send_keys("{BACKSPACE 3}"); time.sleep(1)  # where the box was open already, the space went into it and made the password wrong (31.12, Windows 11)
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
def says(): return any(EN in x for x in probe())  # the program hands out the texts of a new window only from the second reading on: read once, this was blind for a refused terminal (01.01)
def told(wait=8):
    # the window with the reason came up. It is closed again, so that the next one can only be a new one
    t = time.time()
    while not says():
        if time.time() - t > wait: return False
        time.sleep(1)
    for _ in range(3):
        b = [q for l in ("OK", "Close") for q in spots(l) if q.top > 100]  # a message of the login has "OK", one of an open window has "Close". The "Close" of the title bar is another one
        if b: press(max(b, key=lambda q: q.top)); time.sleep(1.5)
        if not says(): return True
    print("the window with the reason cannot be closed"); return False
def four(tag):
    # write, read, rename and delete, by clicks in the window that is open. "no click" = the thing to click on was not there
    o = {}; row = lambda: rows("rd-keep", "remote") or [q for q in [only("remote", "rd-keep")] if q]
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
    # a folder of this computer, Ctrl+V. What is in it afterwards? It is closed again: the window with the reason lies under it
    os.makedirs("C:/rd-paste", exist_ok=True); [os.remove(p) for p in glob.glob("C:/rd-paste/*")]; os.startfile("C:\\rd-paste"); time.sleep(5)
    for w in Desktop(backend="uia").windows():
        if w.class_name() == "CabinetWClass" and "rd-paste" in (w.window_text() or ""):
            w.set_focus(); time.sleep(1); q = w.rectangle(); mouse.click(coords=(q.left + q.width() * 2 // 3, q.top + q.height() * 2 // 3)); time.sleep(1); keyboard.send_keys("^v"); time.sleep(12); break
    else: print("the folder did not open")
    shot(tag); keyboard.send_keys("{ESC}"); time.sleep(1)
    try: w.close()
    except Exception as e: print("folder", e)
    time.sleep(2); front(False); return [p for p in glob.glob("C:/rd-paste/*")]
def key(name): front(False); centre(); time.sleep(1); keyboard.send_keys("{%s}" % name); time.sleep(1)
HELD = []
def silent(on):
    # our program on this computer stands still and answers nothing, as when the network swallows everything. A rule of the firewall is something else:
    # Windows then ends the connection at once, and the other side is told so (31.12, 1.8 seconds after the rule). No window may be read while it is on
    K, N_ = ctypes.windll.kernel32, ctypes.windll.ntdll; K.OpenProcess.restype = ctypes.c_void_p
    if on: HELD[:] = [K.OpenProcess(0x0800, False, int(p)) for p in ps("Get-Process RemoteDesk | % Id").split()]
    r = [(N_.NtSuspendProcess if on else N_.NtResumeProcess)(ctypes.c_void_p(h)) for h in HELD]; print(time.strftime("%H:%M:%S"), "silent", on, "programs %d, answers %s" % (len(HELD), r), flush=True); return bool(r) and not any(r)
def command(tag):
    # makes a folder on the other computer, by typing into the window of the terminal
    for w in wins():
        t = w.window_text() or ""
        if w.class_name() == "RemoteDeskMultiWindow" and "File Transfer" not in t and "Remote Desktop" not in t:
            try: w.maximize(); w.set_focus()
            except Exception as e: print("focus", e)
            time.sleep(2); q = w.rectangle(); mouse.click(coords=((q.left + q.right) // 2, (q.top + q.bottom) // 2)); time.sleep(1); typ("mkdir C:\\Users\\Public\\rd-term-" + tag); keyboard.send_keys("{ENTER}"); time.sleep(5); return True
    print("no window of a terminal"); return False
def terminal(tag):
    # a terminal on the other computer and a command typed into it. What a terminal shows cannot be read here, whether the command ran is seen over there on the disk
    start("--terminal", D["id"], "--password", D["pw"], wait=25); said = says(); shot("terminal-" + tag)
    if said: told()
    print("typed into the terminal:", command(tag)); shot("terminal-%s-typed" % tag); return said
def moving():
    a = ImageGrab.grab((330, 120, 470, 260)).convert("RGB"); time.sleep(1.5); return ImageChops.difference(a, ImageGrab.grab((330, 120, 470, 260)).convert("RGB")).getbbox() is not None
def screen(): return "--connect", D["id"], "--password", D["pw"]
def signed_on():
    first_try(bad()); reads(texts()); a = first_try(D["pw"]); result("control: the right password is accepted", a == "accepted", a); language("en"); return a == "accepted"
def opened_again(tag, tries=2):
    for k in range(tries):
        start(*screen(), wait=25); shot(tag)
        if unlock(tag if not k else "%s-%d" % (tag, k + 1)): return True
    return False
def sure(name):
    # this step needs the computer over there open. If the step that opens it broke off, it is opened here
    if DONE.get(name): return True
    start(*screen(), wait=25); return inside() or unlock("sure")
def points():
    # what the security review asks the running file to show while the computer is locked. A click that is refused behind the lock is done again
    # after the screen was opened, and must work then: so "refused" is never "did not arrive"
    b = os.urandom(200_000); mine = lambda: glob.glob(os.path.expanduser("~/rd-keep-*"))
    for n, x in (("aft-" + hashlib.sha256(b).hexdigest()[:16], b), ("lockme", b[:1000])): open(os.path.expanduser("~/rd-%s.bin" % n), "wb").write(x)
    def open_window():
        files_window(); seen = only("remote", "rd-keep"); shot("points-files"); result("the window for files shows the file of the other computer", bool(seen), ""); return bool(seen)
    def behind():
        ok = send_file("rd-lockme", "lockme"); time.sleep(25); shut = four("locked")  # the other computer locks itself 6 seconds after this file arrived
        result("locked, window for files already open: write, read, rename and delete are each refused with the reason", ok and all(v is True for v in shut.values()), shut); result("locked: the file of the other computer did not come over", ok and not mine(), mine()); return ok
    def sign_in():
        # the window for files stays open meanwhile, as before
        subprocess.Popen([EXE, *screen()]); time.sleep(25); ok = unlock("points") or opened_again("points-again", 1); result("locked: opened from the other side with the Windows password", ok, ""); return ok
    def in_front():
        # opening the screen ends every connection of this test computer. The old window comes back by itself two seconds later, still before the sign-in, and is refused (01.01): so a new one
        if not sure("opened"): return False
        files_window(); opened = four("open"); time.sleep(5); got = mine()
        result("control, unlocked: none of the four is refused", all(v is False for v in opened.values()), opened); result("control, unlocked: the file came over and is identical", bool(got) and all(map(whole, got)), [os.path.basename(p) for p in got])
    def paste_open():
        if not sure("opened"): return False
        start(*screen(), wait=25); key("F6"); time.sleep(40); p = paste("paste-open"); ok = bool(p) and all(map(whole, p)); result("control: a file that is copied there can be pasted here", ok, [os.path.basename(x) for x in p]); return ok
    def paste_locked():
        front(False); key("F6"); time.sleep(40); ok = menu("Insert lock", "points-lock"); time.sleep(4); p = paste("paste-locked"); t = told(); result("locked: a file that was copied before the lock is not pasted, and the reason is shown", ok and not p and t, "lock asked: %s, files: %s, reason: %s" % (ok, len(p), t)); n = 0
        for _ in range(8):
            time.sleep(5)
            if says(): n += 1; told()
        result("locked: the reason does not come up again by itself", n == 0, "%d times in 40 seconds" % n); return ok
    def paste_again():
        front(False); ok = unlock("paste") or opened_again("paste-opened", 1); result("locked again: opened with the Windows password", ok, ""); key("F6"); time.sleep(40); p = paste("paste-again"); result("control, unlocked: the file can be pasted again", bool(p) and all(map(whole, p)), [os.path.basename(x) for x in p])
    def falls_silent():
        # this side falls silent in the middle of a moving picture
        if not sure("paste again"): return False
        option(True); start(*screen(), wait=25); key("F5"); time.sleep(3); a = moving(); key("F4"); s = silent(True); b = None
        try: time.sleep(5); b = moving(); shot("silent"); time.sleep(60)
        finally: silent(False)
        result("control: the picture moved, and stood still once this side was silent", s and a and b is False, "stopped: %s, moved before: %s, after: %s" % (s, a, b)); kill()
    def wrong_one():
        start("--file-transfer", D["id"], "--password", bad(), wait=7); a = state(25); s = " ".join(texts()); R["wrong"] += a == "wrong"; save_refused(); shot("locked-wrong"); result("locked: a wrong password is refused as wrong and is told nothing about the lock", a == "wrong" and EN not in s, a)
    def after_silence(): option(False); ok = opened_again("cut"); result("after the silence: the computer was locked and opened with the Windows password", ok, ""); return ok
    def short_silence():
        if not sure("opened after the silence"): return False
        option(True); start(*screen(), wait=25); key("F5"); key("F3"); s = silent(True)
        try: time.sleep(5)
        finally: silent(False)
        time.sleep(20); shot("short-silence"); centre(.8); time.sleep(1); typ("back after five"); time.sleep(25); key("F2"); return s
    def ordinary_end(): front(False); key("F11"); time.sleep(1); kill(); time.sleep(12); option(False); result("after an ordinary end: the computer was locked and opened with the Windows password", opened_again("end"), "")
    step("signed on", signed_on); step("window for files", open_window, after=["signed on"]); step("behind the lock", behind, after=["window for files"]); step("opened", sign_in, after=["window for files"]); step("unlocked, the same clicks", in_front, after=["signed on"])
    step("paste", paste_open, after=["signed on"]); step("paste behind the lock", paste_locked, after=["paste"]); step("paste again", paste_again, after=["paste"])
    step("silent", falls_silent, after=["signed on"]); step("wrong password behind the lock", wrong_one, after=["silent"]); step("opened after the silence", after_silence, after=["silent"]); step("silent for 5 seconds", short_silence, after=["signed on"]); step("ordinary end", ordinary_end, after=["silent for 5 seconds"])
def fetch_file(tag):
    # chooses the file of the other computer in the window that is open and presses "Receive"
    r = only("remote", "rd-recv"); b = spots("Receive")
    if r and b: press(r); time.sleep(1); press(b[0])
    time.sleep(3); shot(tag); return bool(r and b)
def recv(): return glob.glob(os.path.expanduser("~/rd-recv-*"))
def comes(tag):
    # a file of the other computer comes over and is the same. It is taken away again, so that the next one can only be a new one
    [os.remove(p) for p in recv()]; files_window(); ok = fetch_file(tag); time.sleep(12); got = recv(); ok = ok and bool(got) and all(map(whole, got)); names = [os.path.basename(p) for p in got]; [os.remove(p) for p in got]; return ok, names
def saver():
    # a screen saver that asks for the sign-in. Windows itself says "not locked" while it runs (RD-23). The same connection has to work before it and after the sign-in:
    # otherwise a refusal that never ends would look right too. What the service answered and when the saver ran is written on the other computer
    # both files are there before any window opens: the window for files shows the list from the moment it was opened, a file made later is never in it (01.01)
    for n, x in (("long", os.urandom(80_000_000)), ("late", os.urandom(200_000))): open(os.path.expanduser("~/rd-%s-%s.bin" % (n, hashlib.sha256(x).hexdigest()[:16])), "wb").write(x)
    def before_files(): ok, names = comes("before"); result("before the screen saver: the file of the other computer comes over and is identical", ok, names)
    def before_terminal(): subprocess.Popen([EXE, "--terminal", D["id"], "--password", D["pw"]]); time.sleep(25); probe(); ok = command("before"); shot("terminal-before"); result("before the screen saver: a command could be typed in the terminal", ok, "")
    def long_file():
        # over there the saver starts as soon as the first part of this file is there. The running copy may end, then the program asks for the list again by itself and is refused: that window is closed first
        if not front(True): files_window()
        ok = send_file("rd-long", "long"); own = told(240); shot("long-sent"); result("screen saver: the long file was sent, and when it had ended the window for files was refused and said why", ok and own, "sent: %s, refused and closed again: %s" % (ok, own)); return ok
    def next_one():
        front(True); late = send_file("rd-late", "late"); t = time.time(); time.sleep(3); shot("late-sent"); why = told(20); json.dump({"chosen": late, "from": t, "to": time.time()}, open("done/next.json", "w"))
        result("screen saver, window for files opened before it: the next file, chosen by its name and sent, is refused and says why", late and why, "sent: %s, a new window with the reason: %s" % (late, why)); return late
    def fetch_old():
        front(True); ok = fetch_file("saver-fetch-old"); why = told(20); result("screen saver, window for files opened before it: fetching a file is refused and says why", bool(ok and why and not recv()), "chosen: %s, reason: %s, came: %d" % (ok, why, len(recv()))); return ok
    def old_terminal(): ok = command("behind"); why = told(12); shot("terminal-behind"); result("screen saver, terminal opened before it: a new command is refused and says why", ok and why, "typed: %s, reason: %s" % (ok, why)); return ok
    def new_files():
        files_window(); s = dump("saver-files"); shot("saver-files"); said = says(); result("screen saver: a new window for files says that the computer is locked and shows nothing of it", said and not rows(".", "remote") and not rows("rd-", "remote"), s[:14])
        ok = fetch_file("saver-fetch-new"); time.sleep(9); result("screen saver: no file came over", not recv(), "the file could be chosen: %s, came: %d" % (ok, len(recv())))
    def new_terminal(): result("screen saver: a new terminal is refused and says why", terminal("saver"), "")
    def opened(): ok = opened_again("saver"); result("the screen saver ended and the computer was opened with the Windows password", ok, ""); return ok
    def after_files():
        if not sure("opened"): return False
        ok, names = comes("after"); result("after signing in again: the file of the other computer comes over and is identical", ok, names)
    def after_terminal():
        if not sure("opened"): return False
        result("control, unlocked: a terminal is not refused", not terminal("open"), "")
    def ten_ends():
        # ten more ends of the saver. The other computer looks every 5 ms whether it is open for a moment between the saver and the lock
        if not sure("opened"): return False
        start(*screen(), wait=25); n = 0
        for k in range(10):
            key("F1"); kill(); time.sleep(20); start(*screen(), wait=15); ok = unlock("-end") or opened_again("end-again-%d" % k, 1); n += ok
            if not ok: break
        result("ten times: the saver ended and the computer was opened again", n == 10, "%d times" % n)
    step("signed on", signed_on); step("before: files", before_files, after=["signed on"]); step("before: terminal", before_terminal, after=["signed on"]); step("long file", long_file, after=["signed on"])
    step("next file", next_one, after=["long file"]); step("fetch in the old window", fetch_old, after=["long file"]); step("command in the old terminal", old_terminal, after=["long file", "before: terminal"]); step("new window for files", new_files, after=["long file"]); step("new terminal", new_terminal, after=["long file"])
    step("opened", opened, after=["long file"]); step("after: files", after_files, after=["long file"]); step("after: terminal", after_terminal, after=["long file"]); step("ten ends", ten_ends, after=["signed on"]); save_refused()
def pc():
    def main_window():
        start(wait=25); shot("main"); s = dump("main"); result("portable window opens", bool(s), s[:25])
        result("portable does not push an installation", bool(s) and not [x for x in s if re.search(r"\binstall", x, re.I)], "")
    def passwords():
        a = first_try(bad()); shot("wrong"); result("wrong password refused", a == "wrong", a); reads(texts())
        a = first_try(D["pw"]); result("control: the right password is not reported as refused", a == "accepted", a); save_refused(); return a == "accepted"
    def auto():
        start(*screen(), wait=25); drive("auto")
        print("\n".join(l for l in clog().splitlines() if re.search(r"relay|direct|punch|connected", l, re.I))[-3000:].replace(D["id"], "<id>"))
    def sas():
        ok = menu("Insert Ctrl + Alt + Del", "sas"); time.sleep(5); shot("sas-after"); result("Ctrl+Alt+Del menu item clicked", ok, "")
        if ok: keyboard.send_keys("{ESC}"); time.sleep(4); shot("sas-escaped")
    def relay(): start(*screen(), "--relay", wait=25); drive("relay")
    def administrator():
        keyboard.send_keys("{F9}")
        # the first sign-in of the second administrator takes a while, on the Windows 11 computer longer. Alt+Y is the "Yes" of the prompt
        for k in range(3): time.sleep(45 if WHO == "win11" else 30); shot("uac-prompt-%d" % k); keyboard.send_keys("%y"); time.sleep(10); shot("uac-after-%d" % k)
    def files():
        files_window(); mouse.click(coords=(304, 139)); time.sleep(2); typ("rd-send"); time.sleep(2); shot("files-filter")
        mouse.click(coords=(110, 253)); time.sleep(1); shot("files-selected"); mouse.click(coords=(317, 192)); time.sleep(12); shot("files-sent")
        mouse.click(coords=(690, 139)); time.sleep(2); typ("rd-recv"); time.sleep(2); mouse.click(coords=(494, 253)); time.sleep(1); shot("files-remote")
        mouse.click(coords=(461, 192)); time.sleep(12); shot("files-received"); dump("files")
        got = recv(); result("file fetched from the remote computer is identical", bool(got) and all(map(whole, got)), [os.path.basename(p) for p in got])
    def lock(): start(*screen(), wait=25); ok = menu("Insert lock", "lock"); time.sleep(6); shot("lock-after"); result("lock menu item clicked", ok, ""); return ok
    # RD-13: no files behind the lock, and the other side reads why. The picture still comes
    def locked_files(code, text):
        language(code); files_window(); s = dump("locked-files-" + code); shot("locked-files-" + code)
        result("locked: a connection for files is refused and says why (%s)" % code, any(text in x for x in s) and not any("rd-recv" in x for x in s), s[:14])
    def locked_terminal(): language("en"); result("locked: a terminal is refused and says why", terminal("locked"), "")
    def locked_screen():
        pyperclip.copy("mine"); start(*screen(), wait=40); shot("lock-new-connection"); ok = remote_rect() is not None; result("new connection to a locked computer", ok, "")
        c = pyperclip.paste(); result("locked: text that is copied on the computer does not come over", ok and c == "mine", repr(c[:60]))
    def opened(): front(False); ok = unlock("lock") or opened_again("lock-again", 1); result("locked computer opened from the other side with the Windows password", ok, ""); return ok
    def open_terminal():
        if not sure("opened"): return False
        result("control, unlocked: a terminal is not refused", not terminal("open"), "")
    def middle():
        # locked in the middle: the computer locks itself as soon as the first bytes of this file arrive there
        if not sure("opened"): return False
        a, b = os.urandom(80_000_000), os.urandom(200_000); kill()
        for n, x in (("mid", a), ("nxt", b)): open(os.path.expanduser("~/rd-%s-%s.bin" % (n, hashlib.sha256(x).hexdigest()[:16])), "wb").write(x)
        # when the running copy has ended, the program asks for the list again by itself and is refused: that window is closed first, so that the next one can only be about the next file
        files_window(); ok = send_file("rd-mid", "middle"); print("first file chosen:", ok); own = told(240); shot("middle-sent"); chosen = send_file("rd-nxt", "next"); t = time.time(); time.sleep(3); shot("next-sent"); why = told(20)
        json.dump({"chosen": chosen, "from": t, "to": time.time()}, open("done/next.json", "w")); shot("next-refused"); result("locked in the middle of a series: the next file, chosen by its name and sent, is refused and says why", ok and chosen and why, "the refusal after the running copy was closed first: %s, chosen and sent: %s, a new window with the reason: %s" % (own, chosen, why)); return ok
    def again(): result("opened again after the lock in the middle", opened_again("again"), "")
    b = os.urandom(3_000_000); open(os.path.expanduser("~/rd-send-%s.bin" % hashlib.sha256(b).hexdigest()[:16]), "wb").write(b)
    step("main window", main_window); step("passwords", passwords); step("session", auto, after=["passwords"]); step("Ctrl+Alt+Del", sas, after=["session"]); step("relay", relay, after=["passwords"]); step("administrator prompt", administrator, after=["relay"]); step("files", files, after=["passwords"])
    step("lock", lock, after=["passwords"]); step("locked: files, English", locked_files, "en", EN, after=["lock"]); step("locked: files, Hebrew", locked_files, "he", HE, after=["lock"]); step("locked: terminal", locked_terminal, after=["lock"]); step("locked: screen", locked_screen, after=["lock"])
    step("opened", opened, after=["lock"]); step("terminal", open_terminal, after=["passwords"]); step("locked in the middle", middle, after=["passwords"]); step("opened after the middle", again, after=["locked in the middle"])
    kill(); open("out/client-log.txt", "w", encoding="utf8").write("\n".join(l for l in clog().splitlines() if re.search(r"relay|direct|punch|connected|password|login|error", l, re.I)).replace(D["id"], "<id>").replace(D["pw"], "***"))
if __name__ == "__main__":  # short_from.py uses the helpers only
    MODE = (sys.argv + ["pc"])[1]; begin("win.py " + MODE)
    {"limit_a": limit_a, "limit_b": limit_b, "restart_a": restart_a, "restart_b": restart_b, "points": points, "saver": saver, "pc": pc}[MODE](); kill(); finish("win.py " + MODE)
