# TEST ONLY. A window on the controlled computer that records what really arrives: clicks, text, clipboard.
import glob, json, os, random, subprocess, sys, time, tkinter as tk
F = open("out/target.jsonl", "a", encoding="utf8", buffering=1)
def log(kind, v): F.write(json.dumps({"t": round(time.time(), 1), "kind": kind, "v": v}, ensure_ascii=False) + "\n")
r = tk.Tk(); r.title("rd-target"); r.attributes("-fullscreen", True); r.attributes("-topmost", True)
n = [0]
def click(e): n[0] += 1; log("click", [e.x_root, e.y_root, n[0]]); b.config(text="CLICKS %d" % n[0])
b = tk.Label(r, text="CLICK AREA", font=("Arial", 40), bg="#073B36", fg="white"); b.bind("<Button-1>", click)
b.place(relx=0, rely=0, relwidth=1, relheight=.5)
x = tk.Text(r, font=("Arial", 28), bg="white"); x.place(relx=0, rely=.5, relwidth=1, relheight=.5)
def hebrew(e):
    U.LoadKeyboardLayoutW.restype = wintypes.HKL; U.ActivateKeyboardLayout.argtypes = [wintypes.HKL, wintypes.UINT]
    log("layout", "hebrew %s" % bool(U.ActivateKeyboardLayout(U.LoadKeyboardLayoutW("0000040D", 1), 0)))
def english(e): U.ActivateKeyboardLayout(U.LoadKeyboardLayoutW("00000409", 1), 0); log("layout", "english")
def uac(e):
    # a program that asks for administrator rights, started by a normal administrator user, as on a home computer
    import subprocess; log("uac", "asked"); subprocess.Popen(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-WindowStyle", "Hidden", "-File", "C:/Users/Public/uac1.ps1"], creationflags=0x08000000)
# for the list of the security review (points): marks in time, a moving picture, a copied file, a screen saver that asks for the sign-in
for k_, v_ in (("F4", "cut"), ("F3", "short cut"), ("F2", "short cut over"), ("F11", "ordinary end")): r.bind_all("<%s>" % k_, lambda e, v_=v_: log("mark", v_))
m = tk.Label(r, font=("Arial", 30))
def move():
    if time.time() > last.get("moving", 0): m.place_forget(); return
    m.config(bg="#%06x" % random.randrange(1 << 24), text="%08d" % random.randrange(10 ** 8)); r.after(60, move)
def moving(e): last["moving"] = time.time() + 60; m.place(relx=.3, rely=.02, relwidth=.2, relheight=.4); log("moving", "on"); move()
def copy_file(e):
    p = glob.glob(os.path.expanduser("~/rd-clip-*.bin"))[0]; last["files"] = time.time() + 150
    subprocess.Popen(["powershell", "-NoProfile", "-Command", "Set-Clipboard -Path '%s'" % p], creationflags=0x08000000); log("file copied", os.path.basename(p))
def start_saver(): U.PostMessageW(U.GetAncestor(r.winfo_id(), 2), 0x112, 0xF140, 0); log("saver", "asked to start")
def saver(e, wait=25000):
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Control Panel\Desktop", 0, winreg.KEY_SET_VALUE) as k:
        for n_, v in (("ScreenSaveActive", "1"), ("ScreenSaverIsSecure", "1"), ("ScreenSaveTimeOut", "600"), ("SCRNSAVE.EXE", r"C:\Windows\System32\scrnsave.scr")): winreg.SetValueEx(k, n_, 0, winreg.REG_SZ, v)
    done = [U.SystemParametersInfoW(a, v, None, 3) for a, v in ((0x77, 1), (0x0F, 600), (0x11, 1))]; log("saver", "set %s" % done)
    r.after(wait, start_saver)
def watch():
    # the pair "saver": it starts as soon as the first part of the long file is here
    p = glob.glob(os.path.expanduser("~/rd-long-*"))
    if p: log("long", max(os.path.getsize(q) for q in p)); saver(None, 1)
    else: r.after(100, watch)
r.bind_all("<F5>", moving); r.bind_all("<F6>", copy_file); r.bind_all("<F1>", lambda e: saver(e, 12000 if SAVER_ else 25000)); SAVER_ = (os.environ.get("WHO") or "").startswith("saver")
def session():
    # what Windows itself says: is this session locked (the same question our program asks), and does a screen saver run
    W = ctypes.WinDLL("wtsapi32"); p, n_, b_ = ctypes.c_void_p(), wintypes.DWORD(), wintypes.BOOL()
    ok = W.WTSQuerySessionInformationW(None, 0xFFFFFFFF, 25, ctypes.byref(p), ctypes.byref(n_)); flags = ctypes.c_int.from_address(p.value + 16).value if ok else None
    if ok: W.WTSFreeMemory(p)
    U.SystemParametersInfoW(0x72, 0, ctypes.byref(b_), 0); return {"locked": {0: True, 1: False}.get(flags), "saver": bool(b_.value)}
r.bind_all("<F9>", uac); r.bind_all("<F8>", hebrew); r.bind_all("<F7>", english)
WIN11 = sys.getwindowsversion().build >= 22000
last = {"text": "", "clip": "", "desk": "", "ptr": None, "own": None, "since": 0, "title": None, "held": [], "over": 0}
import ctypes
from ctypes import wintypes
U = ctypes.WinDLL("user32", use_last_error=True); U.OpenInputDesktop.restype = wintypes.HANDLE
U.GetUserObjectInformationW.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p]; U.CloseDesktop.argtypes = [wintypes.HANDLE]
U.GetForegroundWindow.restype = U.GetAncestor.restype = wintypes.HWND; U.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]; U.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
U.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]; U.SystemParametersInfoW.argtypes = [wintypes.UINT, wintypes.UINT, ctypes.c_void_p, wintypes.UINT]
def input_desktop():
    # "Default" = the normal desktop. The secure desktop (Ctrl+Alt+Del, lock screen, UAC) is "Winlogon" or refused.
    h = U.OpenInputDesktop(0, False, 1)
    if not h: return "refused %d" % ctypes.get_last_error()
    b = ctypes.create_unicode_buffer(64); U.GetUserObjectInformationW(h, 2, b, 128, None); U.CloseDesktop(h); return b.value
def poll():
    now_ = time.time()
    s = x.get("1.0", "end-1c")
    if s != last["text"]: last["text"] = s; log("text", s)
    try: c = r.clipboard_get()
    except Exception: c = ""
    if c != last["clip"]: last["clip"] = c; log("clip", c[:200])
    p = wintypes.POINT(); U.GetCursorPos(ctypes.byref(p)); p = [p.x, p.y]
    if p != last["ptr"]: last["ptr"] = p; log("pointer", p)
    # typing goes to the window in front. When another window takes that place it is recorded, and on the phone test taken back after a while
    h = U.GetForegroundWindow(); own = h == U.GetAncestor(r.winfo_id(), 2); t = ctypes.create_unicode_buffer(80); U.GetWindowTextW(h, t, 80); now = "" if own else t.value
    if own != last["own"] or now != last["title"]:
        last["own"] = own; last["title"] = now; last["since"] = time.time(); log("front", "this window" if own else "another window: " + now)
    if WIN11 and not own:
        # windows of the Windows 11 runner image itself (its Start menu, the offer to install WSL) are closed and counted. A real computer does not have them in the way
        if "wsl.exe" in now: subprocess.Popen(["taskkill", "/F", "/IM", "wsl.exe"], creationflags=0x08000000); log("closed", now)
        elif now in ("Start", "Search") and time.time() - last["since"] > 1.5: last["since"] = time.time(); U.keybd_event(0x1B, 1, 0, 0); U.keybd_event(0x1B, 1, 2, 0); log("closed", now)
    held = [n for n, v in (("Shift", 0x10), ("Ctrl", 0x11), ("Alt", 0x12), ("Win", 0x5B)) if U.GetAsyncKeyState(v) & 0x8000]
    if held != last["held"]: last["held"] = held; log("held", held)
    if not own and os.environ.get("WHO") == "android" and time.time() - last["since"] > 6: last["since"] = time.time(); r.lift(); x.focus_force(); log("front", "taken back")
    if (os.environ.get("WHO") or "").startswith(("points", "saver")):
        f = sorted(os.path.basename(q) for q in glob.glob(os.path.expanduser("~/rd-keep*")) + glob.glob(os.path.expanduser("~/rd-aft*")))
        if f != last.get("home"): last["home"] = f; log("home", f)
        w = session()
        if w != last.get("session"): last["session"] = w; log("session", w)
    k = input_desktop()
    if k != last["desk"]: last["desk"] = k; last["left"] = now_; log("desktop", k)
    # while the normal desktop is away for longer, something is copied here again and again, as another program or Windows itself would
    if k != "Default" and now_ - last.get("left", now_) > 10 and now_ - last.get("copied", 0) > 5 and now_ > last.get("files", 0):
        last["copied"] = now_
        if "LogonUI" not in subprocess.run(["tasklist", "/FI", "IMAGENAME eq LogonUI.exe"], capture_output=True, text=True, creationflags=0x08000000).stdout: r.after(500, poll); return  # an administrator prompt, not a locked screen
        try: r.clipboard_clear(); r.clipboard_append("copied behind the lock %d" % now_); r.update(); log("copied", "copied behind the lock %d" % now_)
        except Exception as e: log("copied", "failed: %s" % e)
    r.after(500, poll)
log("screen", [r.winfo_screenwidth(), r.winfo_screenheight()]); log("administrator", bool(ctypes.windll.shell32.IsUserAnAdmin())); poll(); SAVER_ and watch(); r.mainloop()
