# TEST ONLY. The controlled computer: install, check the service, serve a session, uninstall, check what is left.
import glob, hashlib, json, os, re, secrets, string, subprocess, sys, time
from common import *
APP = r"C:\Program Files\RemoteDesk"; EXE = APP + r"\RemoteDesk.exe"
CFG = r"C:\Windows\ServiceProfiles\LocalService\AppData\Roaming\RemoteDesk"
SNAP = r'''
$o=[ordered]@{}
$o.services=@(Get-CimInstance Win32_Service | % Name | sort)
$o.uninstall=@('HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall','HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall','HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall' | % { Get-ChildItem $_ -EA Ignore } | % Name | sort)
$o.hkcr=@(Get-ChildItem Registry::HKEY_CLASSES_ROOT -EA Ignore | ? PSChildName -match 'rustdesk|remotedesk' | % Name)
$o.firewall=@(Get-NetFirewallRule -EA Ignore | ? DisplayName -match 'rustdesk|remotedesk' | % { $_.DisplayName+' '+$_.Direction })
$o.startup=@(Get-ChildItem "$env:ProgramData\Microsoft\Windows\Start Menu\Programs\Startup","$env:APPDATA\Microsoft\Windows\Start Menu\Programs\Startup" -EA Ignore | % Name)
$o.startmenu=@(Get-ChildItem "$env:ProgramData\Microsoft\Windows\Start Menu\Programs" -Recurse -EA Ignore | % FullName | ? { $_ -match 'desk' } )
$o.desktop=@(Get-ChildItem "$env:PUBLIC\Desktop" -EA Ignore | % Name)
$o.run=@('HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Run','HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\Run' | % { (Get-Item $_ -EA Ignore).Property })
$o.programfiles=@(Get-ChildItem 'C:\Program Files','C:\Program Files (x86)' -EA Ignore | % FullName)
$o.tasks=@(Get-ScheduledTask -EA Ignore | ? TaskName -match 'rustdesk|remotedesk' | % TaskName)
$o.sas=[string](Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System' -EA Ignore).SoftwareSASGeneration
$o.data=@("$env:APPDATA\RemoteDesk","$env:LOCALAPPDATA\RemoteDesk","$env:ProgramData\RemoteDesk","C:\Windows\ServiceProfiles\LocalService\AppData\Roaming\RemoteDesk","C:\Windows\System32\config\systemprofile\AppData\Roaming\RemoteDesk" | ? { Test-Path $_ })
$o | ConvertTo-Json -Depth 4 -Compress'''
def snap(): return json.loads(ps(SNAP, 240))
def diff(a, b):
    out = {}
    for k in b:
        x, y = a.get(k) or [], b.get(k) or []
        if isinstance(y, str) or isinstance(x, str):
            if x != y: out[k] = "%r -> %r" % (x, y)
        else:
            x, y = ([x] if not isinstance(x, list) else x), ([y] if not isinstance(y, list) else y)
            add, rem = [i for i in y if i not in x], [i for i in x if i not in y]
            if add or rem: out[k] = {"added": add, "removed": rem}
    return out
def svc(): return ps("$s=Get-CimInstance Win32_Service -Filter \"Name='RemoteDesk'\"; if($s){$s.State+'|'+$s.StartMode+'|'+$s.StartName+'|'+$s.DisplayName+'|'+$s.PathName+'|'+$s.Description+'|'+$s.ProcessId}")
def procs():
    o = ps("Get-CimInstance Win32_Process -Filter \"Name='RemoteDesk.exe'\" | % { [string]$_.ProcessId+'|'+$_.SessionId+'|'+$_.CommandLine }")
    return [l.split("|", 2) for l in o.splitlines() if l.count("|") >= 2]
def pid(flag): return next((p[0] for p in procs() if p[2].strip().endswith(flag)), None)
def get_id():
    for _ in range(20):
        o = sh([EXE, "--get-id"], 30)[1]; m = re.search(r"\b\d{6,12}\b", o)
        if m: return m[0]
        time.sleep(2)
def data_dirs(): return snap()["data"] or []
def host_log():
    return "".join(open(p, encoding="utf8", errors="replace").read() for p in glob.glob(CFG + "/log/**/*.log", recursive=True))
def is11(): return "Windows 11" in ps("(Get-CimInstance Win32_OperatingSystem).Caption")
def window_at(x=None, y=None):
    # title and class of the window in front, or of the window that lies on top at this point
    import ctypes; from ctypes import wintypes
    U = ctypes.WinDLL("user32"); U.GetForegroundWindow.restype = U.WindowFromPoint.restype = U.GetAncestor.restype = wintypes.HWND; U.WindowFromPoint.argtypes = [wintypes.POINT]; U.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
    h = U.GetForegroundWindow() if x is None else U.GetAncestor(U.WindowFromPoint(wintypes.POINT(x, y)), 2); o = []
    for f in (U.GetWindowTextW, U.GetClassNameW): b = ctypes.create_unicode_buffer(120); f(wintypes.HWND(h), b, 120); o.append(b.value)
    return o
def calm():
    # the Windows 11 runner image starts with three things of its own over the screen: Microsoft's first-run page, the open Start menu and a window that offers to install WSL.
    # The page is not accepted: switched off by its own policy and closed. The other two are closed as a person would
    if not is11(): return
    from pywinauto import keyboard
    from PIL import ImageGrab
    t = time.time(); print(sh(r'reg add "HKLM\SOFTWARE\Policies\Microsoft\Windows\OOBE" /v DisablePrivacyExperience /t REG_DWORD /d 1 /f')[1], ps("Get-Process | ? ProcessName -match 'WWAHost|CloudExperience|OOBE' | % { $_.ProcessName; Stop-Process -Id $_.Id -Force }")); time.sleep(10)
    was = window_at()[0]; print("WSL window:", sh("taskkill /F /IM wsl.exe")[1])
    # on 30.12 this window came up in the middle of a word and took three letters. On this throwaway machine it may not start any more: a small program that ends at once starts in its place
    print("WSL blocked:", sh(r'reg add "HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Image File Execution Options\wsl.exe" /v Debugger /t REG_SZ /d "C:\Windows\System32\systray.exe" /f')[1])
    for _ in range(6):
        if window_at()[0] not in ("Start", "Search"): break
        keyboard.send_keys("{ESC}"); time.sleep(3)
    else: print("Esc did not close it:", [sh("taskkill /F /IM " + n)[1] for n in ("SearchHost.exe", "StartMenuExperienceHost.exe")]); time.sleep(8)
    os.makedirs("out/screens", exist_ok=True); ImageGrab.grab().save("out/screens/desktop-before.png")
    result("test computer: no window of Windows 11 itself lies over the screen", window_at()[0] not in ("Start", "Search"), "in front before: %r, now: %s, %ds" % (was, window_at(), time.time() - t))
def gui_install(he=True):
    # the way a person installs: open the file, read the window, press the button
    from pywinauto import Desktop, mouse
    from PIL import ImageGrab
    os.makedirs(os.environ["APPDATA"] + "/RemoteDesk/config", exist_ok=True)
    if he: open(os.environ["APPDATA"] + "/RemoteDesk/config/RemoteDesk_local.toml", "w", encoding="utf8").write("[options]\nlang = 'he'\n")
    subprocess.Popen(["exe\\RemoteDesk-install.exe"]); os.makedirs("out/screens", exist_ok=True); btn = None; seen = []
    for _ in range(12):
        time.sleep(5)
        for w in Desktop(backend="uia").windows():
            try:
                if not w.class_name().startswith("FLUTTER"): continue
                for c in w.descendants():
                    s = (c.window_text() or "").strip()
                    if s and s not in seen: seen.append(s)
                    if s.lower() in ("קבל והתקן", "accept and install"): btn = c.rectangle(); win = w
            except Exception: pass
        if btn: break
    ImageGrab.grab().save("out/screens/install-window.png"); open("out/install-window.txt", "w", encoding="utf8").write("\n".join(seen))
    result("install window opens" + (" in Hebrew" if he else ""), bool(btn) and (not he or "קבל והתקן" in seen), seen[:12])
    if he: result("install window says what is added", any("שירות של Windows" in s and "לא נקבעת סיסמה קבועה" in s for s in seen), "")
    result("no upstream name in the install window", not re.search("rustdesk", " ".join(seen), re.I), "")
    if btn:
        try: win.set_focus(); time.sleep(2)
        except Exception as e: print("focus", e)
        x, y = (btn.left + btn.right) // 2, (btn.top + btn.bottom) // 2
        if not window_at(x, y)[1].startswith("FLUTTER"): r = win.rectangle(); mouse.click(coords=(r.left + 50, r.top + 12)); time.sleep(3)  # what a person does: a click on our window closes the open Start menu
        top = window_at(x, y); result("the install button is not covered by another window", top[1].startswith("FLUTTER"), top); mouse.click(coords=(x, y))
    time.sleep(6); ImageGrab.grab().save("out/screens/install-running.png")
def install():
    os.makedirs("out", exist_ok=True); a = snap(); json.dump(a, open("before.json", "w"))
    result("sessions on this runner", None, sh("query session")[1])
    t = time.time(); final = os.environ.get("FINAL") == "1"
    calm(); t = time.time()
    print(ps("$o=Get-CimInstance Win32_OperatingSystem; $o.Caption+' '+$o.Version+' '+$o.OSArchitecture+' boot '+$o.LastBootUpTime"))
    if final and os.environ.get("WHO") in ("android", "win11"):
        try: gui_install()
        except Exception as e: print("window install:", e)
        u = time.time()
        while not svc() and time.time() - u < 900: time.sleep(5)  # asked 36 times before, also when it was there long ago: on Windows 11 one question takes 20 s, so the line below said 980 s
        result("installed from the window", bool(svc()), svc()[:12])
    if not svc(): subprocess.run(["exe\\RemoteDesk-install.exe", "--silent-install"], timeout=240)
    while time.time() - t < 150 and not svc().startswith("Running"): time.sleep(2)
    s = svc(); result("service running, automatic, our name", s.startswith("Running|Auto|") and "RemoteDesk Service" in s and EXE in s, s + " | after %ds" % (time.time() - t))
    time.sleep(8)
    rc, o = sh([sys.executable, "res/remotedesk/brand_windows.py", "scan", APP, "exe"]); open("out/file-details.txt", "w", encoding="utf8").write(o)
    result("version details of every exe and dll carry no upstream name", rc == 0, o.splitlines()[-3:])
    b = snap(); d = diff(a, b); json.dump(d, open("out/installed-changes.json", "w"), indent=1)
    result("what the installer added", None, json.dumps(d))
    result("no upstream name in anything added", "rustdesk" not in json.dumps(d).lower(), "")
    result("no Windows policy changed", a["sas"] == b["sas"], "%r %r" % (a["sas"], b["sas"]))
    files = [os.path.relpath(p, APP) for p in glob.glob(APP + "/**/*", recursive=True) if os.path.isfile(p)]
    result("no file name with the upstream name", not [f for f in files if "rustdesk" in f.lower()], "%d files; %s" % (len(files), [f for f in files if "rustdesk" in f.lower()]))
    result("uninstall entry", None, ps("Get-ItemProperty 'HKLM:\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\RemoteDesk' | select DisplayName,Publisher,DisplayVersion,InstallLocation,UninstallString | ConvertTo-Json -Compress"))
    result("version info of our files", None, ps("Get-ChildItem '%s\\*' -Include *.exe,*.dll | %% { $v=$_.VersionInfo; $_.Name+': '+$v.ProductName+' / '+$v.CompanyName }" % APP))
    reg = [l for k in (r"HKLM\SOFTWARE\RemoteDesk", r"HKCR\remotedesk", r"HKCR\.remotedesk", r"HKLM\SYSTEM\CurrentControlSet\Services\RemoteDesk", r"HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\RemoteDesk") for l in sh('reg query "%s" /s' % k)[1].splitlines() if "rustdesk" in l.lower()]
    result("no upstream name in our registry keys", not reg, reg)
    result("service recovery after a crash", "RESTART" in sh("sc qfailure RemoteDesk")[1], sh("sc qfailure RemoteDesk")[1])
    result("processes", None, [p[1:] for p in procs()])
    i = get_id(); result("computer has an ID", bool(i), "%d digits" % len(i or "")); mask(i or "none")
    cfg = "".join(open(f, encoding="utf8", errors="replace").read() for f in glob.glob(CFG + "/config/RemoteDesk.toml"))
    result("no permanent password by default", bool(cfg) and not re.search(r"(?m)^password\s*=\s*'[^']+'", cfg), "config found: %s, password line: %s" % (bool(cfg), bool(re.search(r"(?m)^password\s*=", cfg))))
    old = pid("--server"); sh(["taskkill", "/F", "/PID", str(old)]); t = time.time()
    while time.time() - t < 60 and pid("--server") in (None, old): time.sleep(1)
    result("main process killed: service starts it again", pid("--server") not in (None, old), "new process after %ds" % (time.time() - t))
    old = pid("--service"); sh(["taskkill", "/F", "/PID", str(old)]); t = time.time()
    while time.time() - t < 60 and pid("--service") in (None, old): time.sleep(1)
    time.sleep(5); result("service process killed: Windows starts it again", pid("--service") not in (None, old) and svc().startswith("Running"), "new process after %ds, %s" % (time.time() - t, svc()[:12]))
    sh("net stop RemoteDesk"); time.sleep(3); st = svc()[:7]; gone = pid("--server") is None; sh("net start RemoteDesk"); time.sleep(8)
    result("same ID after service stop and start", get_id() == i, "stopped state: %s, main process gone while stopped: %s" % (st, gone))
    ab = string.ascii_letters + string.digits; pw = "".join(secrets.choice(ab) for _ in range(14)) + "7aZ"; mask(pw)
    o = sh([EXE, "--password", pw])[1]; result("permanent password set from an administrator command", "Done" in o, o.replace(pw, "***"))
    cfg = "".join(open(f, encoding="utf8", errors="replace").read() for f in glob.glob(CFG + "/config/RemoteDesk.toml"))
    result("password is not stored as plain text", pw not in cfg, "")
    # off by default, as shipped. Without it every terminal would be refused for this reason and not for the lock
    if os.environ.get("WHO") in PC + POINTS + SAVER + SHORT: sh([EXE, "--option", "enable-terminal", "Y"]); time.sleep(3); o = sh([EXE, "--option", "enable-terminal"])[1].strip(); result("terminal switched on for this test", o == "Y", o)
    if os.environ.get("WHO") in PC + POINTS + SAVER + SHORT: result("test computer set to lock like Windows 11 (no Ctrl+Alt+Del first)", sh(["reg", "add", r"HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System", "/v", "DisableCAD", "/t", "REG_DWORD", "/d", "1", "/f"])[0] == 0, "")
    if os.environ.get("WHO") in PC + POINTS + SAVER + SHORT:
        k = r"HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System"; print(sh('reg query "%s"' % k)[1]); print(sh(r'reg query "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Authentication\LogonUI"')[1])
        for n, v in (("dontdisplaylastusername", 0), ("DontDisplayLockedUserId", 1), ("HideFastUserSwitching", 0)): sh('reg add "%s" /v %s /t REG_DWORD /d %d /f' % (k, n, v))
    osw = "Aa1" + "".join(secrets.choice(ab) for _ in range(13)); mask(osw)
    rc, o = sh(["net", "user", os.environ["USERNAME"], osw]); result("throwaway Windows password for the lock screen test", rc == 0, "")
    if os.environ.get("WHO") in ("win", "win11"):
        k = r"HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System"
        for n, v in (("ConsentPromptBehaviorAdmin", 5), ("PromptOnSecureDesktop", 1)): sh('reg add "%s" /v %s /t REG_DWORD /d %d /f' % (k, n, v))
        # 12 characters: for more than 14 "net user /add" asks a question and creates nothing
        up = "Aa1" + "".join(secrets.choice(ab) for _ in range(9)); mask(up); made = [sh(["net", "user", "rdtest", up, "/add", "/y"]), sh(["net", "localgroup", "Administrators", "rdtest", "/add"])]
        result("test computer: a second administrator for the administrator prompt", all(m[0] == 0 for m in made), [(m[0], m[1].replace(up, "***")[:150]) for m in made])
        open("C:/Users/Public/uac1.ps1", "w").write("$c=New-Object Management.Automation.PSCredential('rdtest',(ConvertTo-SecureString '%s' -AsPlainText -Force)); try { Start-Process powershell -Credential $c -WorkingDirectory C:\\Users\\Public -ArgumentList '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File C:\\Users\\Public\\uac2.ps1' -EA Stop } catch { \"$_\" > C:\\Users\\Public\\uac-error1.txt }" % up)
        open("C:/Users/Public/uac2.ps1", "w").write("whoami > C:\\Users\\Public\\uac-asked.txt; try { Start-Process cmd -Verb RunAs -ArgumentList '/c whoami /groups > C:\\Users\\Public\\uac-ok.txt' -EA Stop } catch { \"$_\" > C:\\Users\\Public\\uac-error2.txt }")
    b = os.urandom(3_000_000); open(os.path.expanduser("~/rd-recv-%s.bin" % hashlib.sha256(b).hexdigest()[:16]), "wb").write(b)
    if os.environ.get("WHO") in POINTS:
        for n in ("keep", "clip"): b = os.urandom(300_000); open(os.path.expanduser("~/rd-%s-%s.bin" % (n, hashlib.sha256(b).hexdigest()[:16])), "wb").write(b)
    json.dump({"id": i, "pw": pw, "os": osw}, open("creds.json", "w"))
def seal_all(who):
    d = json.load(open("creds.json")); [mask(v) for v in d.values()]
    for w in who:
        ok = fetch("pub-" + w, "pubs/" + w, 720); result("controller ready: " + w, ok)
        if ok: seal(w, d)
MID = {}
def lock_in_the_middle():
    # RD-13: locks this computer as soon as the first part of the file rd-mid-... is here
    import ctypes
    while True:
        p = glob.glob(os.path.expanduser("~/rd-mid-*"))
        if p:
            size = max(os.path.getsize(x) for x in p); ok = ctypes.windll.user32.LockWorkStation(); MID.update(size=size, locked=bool(ok), names=[os.path.basename(x) for x in p]); print("locked in the middle:", MID, flush=True); return
        time.sleep(.1)
def lock_after_a_file():
    # locks this computer 6 seconds after the file rd-lockme.bin arrived, so that the window that sent it is finished
    import ctypes
    while not glob.glob(os.path.expanduser("~/rd-lockme*")): time.sleep(.5)
    time.sleep(6); print("locked after a file:", ctypes.windll.user32.LockWorkStation(), flush=True)
THEIRS = {}
def judged(name, ok, how, ran, nothing=False):
    # a line about something the other side has to do first. If that step over there did not run to its end, "it is not here" says nothing about our program.
    # nothing=True: the line is good when nothing came. Without the step it would be good for free
    missing = [x for x in ((ran,) if isinstance(ran, str) else ran) if not THEIRS.get(x)]
    if not missing or (ok and not nothing) or (nothing and not ok): result(name, bool(ok), how)
    else: not_run(name, "on the other side this step did not run to its end: %s. Here: %s" % (", ".join(missing), how))
def judge(ev, log):
    # the list of the security review, seen from the computer that is controlled
    from datetime import datetime
    desk = [(e["t"], e["v"]) for e in ev if e["kind"] == "desktop"]; mark = {e["v"]: e["t"] for e in ev if e["kind"] == "mark"}
    away = lambda t: ([v for u, v in desk if u <= t] or ["Default"])[-1] != "Default"
    lines = [(datetime.fromisoformat(m[1] + m[2]).timestamp(), m[3]) for m in re.finditer(r"\[(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)\.\d+ ([+-]\d\d:\d\d)\] (.*)", log)]
    closed = lambda t, n=60: [l.split("Connection closed: ")[1][:90] for u, l in lines if t - 1 <= u <= t + n and "Connection closed: " in l]
    home = [(e["t"], set(e["v"])) for e in ev if e["kind"] == "home"]; steps = [(t, sorted(b - a), sorted(a - b), away(t) or away(t - 1)) for (_, a), (t, b) in zip(home, home[1:])]
    show = [("behind the lock" if s else "open", "came %s" % a if a else "", "went %s" % g if g else "") for _, a, g, s in steps]
    judged("locked: nothing on the disk of this computer was written, renamed or deleted", bool(home) and any(away(t) for t, _ in desk) and not any(s for *_, s in steps), show, "behind the lock", True)
    no = [t for t in times(log, "Request for files refused: this computer is locked") if away(t)]  # a refusal counts only if this computer wrote it too
    judged("locked: this computer wrote a refusal for each of the four clicks and for the paste", len(no) >= 5, "%d such lines while it was locked, %d in all" % (len(no), len(times(log, "Request for files refused"))), ("behind the lock", "paste behind the lock"))
    ever = set().union(*(b for _, b in home)) if home else set(); last = home[-1][1] if home else {"?"}
    judged("control, unlocked: the same clicks wrote, renamed and deleted here", any(x.startswith("rd-aft") for x in last) and "rd-keep-new.bin" in ever and not any(x.startswith("rd-keep") for x in last), show, "unlocked, the same clicks")
    def after(name, limit):
        t = mark.get(name); u = next((u for u, v in desk if t and u >= t and v != "Default"), None); s = round(u - t, 1) if u else None
        return t, s, s is not None and s <= limit, "locked after %s s, what the service wrote: %s" % (s, closed(t) if t else "the mark did not arrive")
    # the rule of 30 seconds without any answer ends it at the latest. The security review expects about 15 seconds on a direct connection
    t, s, ok, how = after("cut", 45); admin = [e["v"] for e in ev if e["kind"] == "administrator"]; judged("the other side falls silent in the middle of a moving picture: this computer locked itself", ok, "%s, the window in front runs as administrator: %s" % (how, admin), "silent")
    t, u = mark.get("short cut"), mark.get("short cut over"); text = next((e["t"] for e in ev if e["kind"] == "text" and "back after five" in e["v"]), None)
    judged("the other side was silent for 5 seconds: the session goes on and nothing is locked", bool(t and u and text and t < text < u) and not any(t <= x <= u and v != "Default" for x, v in desk), "typed text arrived %s s after the silence began, connections closed meanwhile: %s" % (round(text - t, 1) if t and text else None, closed(t, 50) if t else "no mark"), "silent for 5 seconds")
    judged("ordinary end with the option: this computer locked itself", after("ordinary end", 25)[2], after("ordinary end", 25)[3], "ordinary end")
def times(log, text):
    from datetime import datetime; return [datetime.strptime(m, "%Y-%m-%d %H:%M:%S.%f %z").timestamp() for m in re.findall(r"\[(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d\.\d+ [+-]\d\d:\d\d)\][^\n]*" + re.escape(text), log)]
def whole(pattern):
    p = glob.glob(os.path.expanduser(pattern)); b = open(p[0], "rb").read() if p else b""; return bool(p) and hashlib.sha256(b).hexdigest()[:16] in p[0], len(b)
def next_file(who, log, what, ran):
    # this computer itself has to have refused the next file, at the moment when the other side pressed "Send"
    f = "done/%s/next.json" % who; nx = json.load(open(f)) if os.path.exists(f) else {}; no = times(log, "Request for files refused: this computer is locked"); hit = [round(x - nx["from"]) for x in no if nx and nx["from"] - 2 <= x <= nx["to"] + 2]
    judged(what + ": the next file was really sent, and this computer refused it at that moment", bool(nx.get("chosen") and hit), "sent: %s, refused %s seconds after it, all refusals of this kind: %d" % (nx.get("chosen"), hit, len(no)), ran)
def typed(name, opened, **shut):
    # shut: the command that must not have run here, and the step of the other side that typed it
    here = {n: os.path.isdir("C:/Users/Public/rd-term-" + n) for n in ["open", *shut]}; judged("control, unlocked: a command typed in the terminal ran here", here["open"], here, opened)
    for n, step_ in shut.items():
        line = "%s: a command typed in the terminal did not run here (%s)" % (name, n)
        if THEIRS.get(opened) and not here["open"] and not here[n]: result(line, None, "says nothing: no command ran here at all")
        else: judged(line, not here[n], here, step_, True)
def judge_saver(ev, log):
    # RD-23, from the readings of states.py: Windows says "not locked" while the saver runs, and in just that time every answer has to be a refusal
    from states import ends
    L = [json.loads(l) for l in open("out/states.jsonl", encoding="utf8")] if os.path.exists("out/states.jsonl") else []; S = [x for x in L if "locked" in x]
    at = lambda t: next((x for x in reversed(S) if x["t"] <= t), {}); on = [x for x in S if x["saver"] and not x["locked"]]; first = on and S[S.index(on[0]) + 1:][:1]
    judged("the screen saver ran, and Windows itself said that the computer was not locked", bool(on), "%d times, the first time for %s s" % (len(on), round(first[0]["t"] - on[0]["t"]) if first else "?"), "long file")
    for text, name, ran in (("Connection for files refused", "a new connection for files", "new window for files"), ("Connection for a terminal refused", "a new terminal", "new terminal"), ("Request for files refused", "a request in a window for files opened before it", "long file"), ("Request for a terminal refused", "a command in a terminal opened before it", "command in the old terminal")):
        k = [x for x in times(log, text) if at(x).get("saver") and not at(x).get("locked")]; judged("screen saver: %s was refused, written by this computer while the saver ran" % name, bool(k), "%d such lines while it ran, %d in all" % (len(k), len(times(log, text))), ran)
    ok, size = whole("~/rd-long-*.bin"); had = next((e["v"] for e in ev if e["kind"] == "long"), None); judged("screen saver: the copy that ran ended well", ok and had is not None and had < 80_000_000, "when the saver was started %s bytes were here, at the end %d of 80000000" % (had, size), "long file")
    late = glob.glob(os.path.expanduser("~/rd-late-*")); judged("screen saver: nothing of the next file came", not late, [os.path.basename(x) for x in late], ("long file", "next file"), True); typed("screen saver", "after: terminal", behind="command in the old terminal", saver="new terminal"); judged("before the screen saver: a command typed in the terminal ran here", os.path.isdir("C:/Users/Public/rd-term-before"), "", "before: terminal")
    # Windows 11 did say "open" in between (31.12). The program stays closed for 3 s after it last saw a saver, and it looks once a second
    E = ends(L); seen = [x for x in E if x["locked"] and x["pause_ms"] <= 25]; free = [x for x in E if x["open_ms"] > 0]
    judged("between the end of the screen saver and the lock Windows never says for longer than 1 s that the computer is open", len(seen) >= 10 and all(x["open_ms"] <= 1000 for x in E), "%d ends, %d of them read without a pause, open in between: %d times, longest %.0f ms; longest pause between two readings %.0f ms" % (len(E), len(seen), len(free), max([x["open_ms"] for x in E] or [0]), max([x["pause_ms"] for x in E] or [0])), "ten ends")
def serve(who):
    from PIL import ImageGrab
    if {"win", "win11"} & set(who): import threading; threading.Thread(target=lock_in_the_middle, daemon=True).start()
    if set(POINTS) & set(who): import threading; threading.Thread(target=lock_after_a_file, daemon=True).start()
    os.makedirs("out/screens", exist_ok=True); subprocess.Popen([sys.executable, ".github/rdtest/target.py"])
    if set(SAVER) & set(who): subprocess.Popen([sys.executable, ".github/rdtest/states.py", "out/states.jsonl"])
    left, t, n, restarted = set(who), time.time(), 0, False
    while left and time.time() - t < 60 * int(os.environ.get("HOLD_MIN", "25")):
        try: ImageGrab.grab().save("out/screens/h%03d.jpg" % n, quality=55)
        except Exception as e: print("grab", e)
        n += 1; time.sleep(6)
        if n % 7 == 0 and not restarted and any("blocked-" + w in artifacts() for w in who):
            restarted = True; sh("net stop RemoteDesk"); time.sleep(3); sh("net start RemoteDesk"); print("service restarted to clear the block")
        if n % 7 == 0: left -= {w for w in left if "done-" + w in artifacts()}
    result("controllers finished", not left, "still open: %s" % sorted(left))
    got = {w: fetch("done-" + w, "done/" + w, 300) for w in who}  # first, so that every judge below knows which steps of the other side ran to their end
    for w in who:
        if os.path.exists("done/%s/steps.json" % w): THEIRS.update(json.load(open("done/%s/steps.json" % w)))
    print("steps of the other side:", THEIRS, flush=True)
    ev = [json.loads(l) for l in open("out/target.jsonl", encoding="utf8")] if os.path.exists("out/target.jsonl") else []
    desk = [e["v"] for e in ev if e["kind"] == "desktop"]; osw = json.load(open("creds.json"))["os"]; txt = [e["v"].replace(osw, "<password>") for e in ev if e["kind"] == "text"]
    # the throwaway Windows password must not stay in the evidence, whole or half typed
    part = re.compile("(%s)" % "|".join(re.escape(osw[:k]) for k in range(len(osw), 3, -1)))
    if os.path.exists("out/target.jsonl"): open("out/target.jsonl", "w", encoding="utf8").writelines(json.dumps(dict(e, v=part.sub("<password>", e["v"])) if isinstance(e["v"], str) else e, ensure_ascii=False) + "\n" for e in ev)
    pc = bool({"win", "win11"} & set(who)); nc = len([e for e in ev if e["kind"] == "click"]); log = host_log(); s = txt[-1] if txt else ""
    def clicks():
        if pc: judged("clicks that arrived", nc >= 4, "%d of 4 sent" % nc, ("session", "relay"))
        elif set(POINTS + SAVER) & set(who): judged("clicks that arrived", nc >= 1, nc, "opened")
        else: result("clicks that arrived", None if "limit" in who else nc >= 1, nc)
        result("text that arrived", None, s)
    def typing():
        want = ["auto Hello123", "שלום עולם auto", "relay Hello123", "שלום עולם relay"]; judged("English, Hebrew and pasted text arrived in both sessions", all(w in s for w in want) and s.count("שלום עובד") == 2, s, ("session", "relay"))
        # a key like Ctrl that stays pressed after a session would change the meaning of the next key or click
        h = [(e["t"], e["v"]) for e in ev if e["kind"] == "held"]; long = [(v, round(u - t, 1)) for (t, v), (u, _) in zip(h, h[1:]) if v and u - t > 3]; result("no Ctrl, Alt, Shift or Windows key stays pressed", not long and not (h and h[-1][1]), "longer than 3 s: %s, last: %s" % (long, h[-1:] ))
        result("windows of the test computer itself that were closed", None, [e["v"] for e in ev if e["kind"] == "closed"])
    def phone():
        result("English typed on the phone at the speed of a quick typist arrived in order", "hitypefastorder" in s, s); result("letters fired by a program in one burst, without any gap (information)", None, "in order: %s" % ("phone123" in s)); result("control: English and a dot from the Hebrew keyboard arrived", "ctl" in s and "." in s, s); result("Hebrew typed on the phone arrived", "שלום" in s, s); result("Hebrew word typed again without pauses, letters in order", s.count("שלום") >= 2, s)
        L = [l.strip() for l in s.split("\n")]; new = os.environ.get("APK_FIXED") == "1"; result("whole English words from the phone keyboard (swiped, and a suggestion that completes) arrived whole", "keyboard" in L and "thanks" in L, L)
        result("whole Hebrew words from the phone keyboard (swiped, two in a row, and a suggestion that completes) arrived whole", all(w in L for w in ("מקלדת", "שלום עולם", "תודה")), L)
        # the store version of the phone app has a known fault here, and the code says exactly what comes out of it. It is seen here once, and must be gone in the version with the fix
        result("a suggestion that replaces letters already typed arrived as chosen, English and Hebrew" if new else "store version of the phone app, known fault with replaced letters (information)", "hello" in L[-6:] and "שלום" in L if new else None, "the last lines: %s, as the code of the store version says (heloo, שלמו): %s" % (L[-4:], "heloo" in L and "שלמו" in L))
        result("a word swiped by finger on the phone's own keyboard (information)", None, L[1:2])
        result("which window was in front", None, [e["v"] for e in ev if e["kind"] == "front"][:12])
    def administrator():
        P = "C:/Users/Public/uac-"; read = lambda n: open(P + n + ".txt", "rb").read().decode("utf-16" if open(P + n + ".txt", "rb").read(2) == b"\xff\xfe" else "utf8", "replace").strip() if os.path.exists(P + n + ".txt") else None
        t0 = next((e["t"] for e in ev if e["kind"] == "uac"), None); asked = bool(t0) and any(e["kind"] == "desktop" and e["v"] != "Default" and 0 <= e["t"] - t0 < 100 for e in ev)
        judged("secure screen seen (Ctrl+Alt+Del, lock%s) and left again" % (", administrator prompt" if asked else ""), len([d for d in desk if d != "Default"]) >= 2 + asked and desk[-1] == "Default", desk, ("Ctrl+Alt+Del", "lock"))
        judged("administrator prompt approved from the remote side", asked and "S-1-16-12288" in (read("ok") or ""), "asked by: %s, secure screen came up: %s, program ran: %s, as administrator: %s, errors: %s %s, end of its own report: %s" % (read("asked"), asked, read("ok") is not None, "S-1-16-12288" in (read("ok") or ""), read("error1"), read("error2"), (read("ok") or "")[-150:]), "administrator prompt")
    def refusals():
        mine = {k: log.count(v) for k, v in {"wrong": "Login refused: wrong password", "minute": "attempts in this minute", "total": "attempts in total"}.items()}
        for w in who:
            theirs = json.load(open("done/%s/refused.json" % w)) if got[w] and os.path.exists("done/%s/refused.json" % w) else None
            result("refusals: the service log agrees with the other computer (" + w + ")", None if os.environ.get("FINAL") != "1" else mine == theirs and mine["wrong"] > 0, "service log %s, other computer %s" % (mine, theirs))
    def received():
        f = glob.glob(os.path.expanduser("~/rd-send-*.bin")); ok, size = whole("~/rd-send-*.bin")
        judged("file received from the other computer is identical", ok, "%s %d bytes" % ([os.path.basename(p) for p in f], size), "files")
    def middle():
        p = glob.glob(os.path.expanduser("~/rd-mid-*.bin")); b = open(p[0], "rb").read() if p else b""
        judged("locked in the middle of a series: the running copy ended well", bool(p and MID.get("locked") and MID["size"] < 80_000_000) and hashlib.sha256(b).hexdigest()[:16] in p[0], "at the lock %s bytes were here, at the end %d of 80000000" % (MID.get("size"), len(b)), "locked in the middle")
        n = glob.glob(os.path.expanduser("~/rd-nxt-*")); judged("locked in the middle of a series: nothing of the next file came", bool(p) and not n, [os.path.basename(x) for x in n], "locked in the middle", True)
        k = [e["v"] for e in ev if e["kind"] == "copied"]; judged("control: something was copied here while the screen was locked", bool(k) and not any("failed" in x for x in k), k[:4], "locked: screen")
        judged("the service log says why files were refused", "files refused: this computer is locked" in log, log.count("files refused: this computer is locked"), "locked: files, English")
        next_file(who[0], log, "locked in the middle of a series", "locked in the middle"); typed("locked", "terminal", locked="locked: terminal")
    step("clicks", clicks)
    if set(POINTS) & set(who): step("the list of the review", judge, ev, log)
    if pc: step("typing", typing); step("administrator prompt", administrator); step("locked in the middle", middle)
    if "android" in who: step("phone", phone)
    if pc or glob.glob(os.path.expanduser("~/rd-send-*.bin")): step("received", received)
    if THEIRS or glob.glob("done/*/refused.json"): step("refusals", refusals)
    if set(SAVER) & set(who): step("next file", next_file, who[0], log, "screen saver", "next file"); step("screen saver", judge_saver, ev, log)
    result("policy after the session", None, repr(snap()["sas"])); keep = re.compile(r"SAS|login|password|relay|punch|connection|session|error|direct|file", re.I); tot = 0
    with open("out/host-log.txt", "w", encoding="utf8") as f:
        for p in glob.glob(CFG + "/log/**/*.log", recursive=True):
            for l in open(p, encoding="utf8", errors="replace"):
                if keep.search(l): f.write(os.path.basename(os.path.dirname(p)) + " " + l); tot += 1
    result("host log lines kept", None, tot)
def direct():
    # both sides on this one computer, so no relay is needed: proves the direct route only, not two networks
    from PIL import ImageGrab
    d = json.load(open("creds.json")); [mask(v) for v in d.values()]
    ps("Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | ? CommandLine -match 'target.py' | % { Stop-Process -Id $_.ProcessId -Force }")
    c = subprocess.Popen(["exe\\RemoteDesk.exe", "--connect", d["id"], "--password", d["pw"]]); time.sleep(30)
    try: ImageGrab.grab().save("out/screens/direct.jpg", quality=60)
    except OSError as e: print("grab", e)
    log = "".join(open(p, encoding="utf8", errors="replace").read() for p in glob.glob(os.environ["APPDATA"] + "/RemoteDesk/log/**/*.log", recursive=True))
    l = [re.sub(r"^.*?INFO ", "", x) for x in log.splitlines() if re.search(r"punch|used to establish|relay requested", x)]
    result("direct route on one computer", any("establish TCP" in x or "establish UDP" in x or "punch" in x and "used to" in x for x in l), " ; ".join(l).replace(d["id"], "<id>"))
def box(answer):
    # the uninstall question, answered with real keys. None: only read it
    from pywinauto import Desktop
    from PIL import ImageGrab
    for _ in range(30):
        time.sleep(1)
        w = [x for x in Desktop(backend="win32").windows(class_name="#32770") if x.window_text() == "RemoteDesk"]
        if w: break
    else: return ""
    time.sleep(1); s = " | ".join(c.window_text() for c in w[0].children() if c.window_text()); d = w[0].send_message(0x400) & 0xffff
    try: ImageGrab.grab().save("out/screens/uninstall-question-%d.png" % answer)
    except OSError as e: print("grab", e)
    result("the default button is No: keep the settings", d == 7, "default button id %d (6 yes, 7 no, 2 cancel)" % d)
    w[0].post_message(0x111, answer, 0); return s
def uninstall():
    a = json.load(open("before.json")); t = time.time(); final, who = os.environ.get("FINAL") == "1", os.environ.get("WHO"); remove = False
    os.makedirs("out/screens", exist_ok=True)
    if not final: subprocess.Popen([EXE, "--uninstall"])
    elif who in ("win", "win11"):
        subprocess.Popen([EXE, "--uninstall"]); s = box(2); time.sleep(8); result("uninstall asks", "ID" in s or "מזהה" in s, s)
        result("cancel leaves it installed", svc().startswith("Running") and os.path.exists(EXE), svc()[:12]); t = time.time()
        subprocess.Popen([EXE, "--uninstall"]); s = box(7); result("asked again, answered No", bool(s), "")
    elif who == "android":
        remove = True; subprocess.Popen([EXE, "--uninstall"]); s = box(6); result("uninstall question in Hebrew", "מזהה" in s, s)
    else:
        i = get_id(); subprocess.Popen([EXE, "--uninstall", "--silent"])
        while time.time() - t < 90 and (svc() or os.path.exists(EXE)): time.sleep(2)
        time.sleep(5); result("silent uninstall keeps the settings", os.path.exists(CFG + "/config/RemoteDesk.toml") and not svc(), "")
        subprocess.run(["exe\\RemoteDesk-install.exe", "--silent-install"], timeout=240); time.sleep(20)
        cfg = open(CFG + "/config/RemoteDesk.toml", encoding="utf8").read(); result("installed again: same ID, password still set", get_id() == i and bool(re.search(r"(?m)^password\s*=\s*'[^']+'", cfg)), "same ID: %s" % (get_id() == i))
        remove = True; t = time.time(); subprocess.Popen([EXE, "--uninstall", "--silent", "--remove-data"])
    while time.time() - t < 90 and (svc() or os.path.exists(EXE)): time.sleep(2)
    time.sleep(6); d = diff(a, snap()); json.dump(d, open("out/after-uninstall.json", "w"), indent=1)
    # Windows 11 installs OneDrive for the user in the first minutes after sign-in, with or without us. Only those entries are set aside, and they are listed
    own = {}
    for k, v in list(d.items()):
        if isinstance(v, dict):
            own[k] = [i for x in v.values() for i in x if re.search("OneDrive|ODPhotos", i)]; v = {s: [i for i in x if i not in own[k]] for s, x in v.items()}; d[k] = v
            if not v["added"] and not v["removed"]: d.pop(k)
    result("changes by Windows itself during the test (OneDrive), set aside", None, {k: v for k, v in own.items() if v})
    data = d.pop("data", None); result("service removed", not svc(), "after %ds" % (time.time() - t))
    result("program folder removed", not os.path.exists(APP), ""); result("no process left", not procs(), [p[2] for p in procs()])
    result("nothing else left behind", not d, json.dumps(d)); left = (data or {}).get("added", [])
    if final: result("settings " + ("deleted" if remove else "kept") + " as asked", (not left) if remove else CFG in left, json.dumps(left))
    else: result("settings folders left", None, json.dumps(left))
    left = [p for p in glob.glob(CFG + "/config/*")]; result("files left in the service profile", None, [os.path.basename(p) for p in left])
def restart():
    # a real restart of this computer. The job itself does not survive it, the other runner is the witness
    who = os.environ["WHO"]; ok = fetch("ready-" + who, "ready", 900); print("other computer connected before the restart:", ok)
    print(ps("(Get-CimInstance Win32_OperatingSystem).LastBootUpTime"), sh("query session")[1], flush=True)
    if ok:
        # sign the user out: nobody is signed in, like after a restart. The job is lost here too
        s = ps("(Get-Process -Id $PID).SessionId"); print("signing out session", s, flush=True); print(sh("logoff " + s), flush=True); time.sleep(120)
if __name__ == "__main__":
    f = sys.argv[1]; f_ = {"install": install, "seal": lambda: seal_all(sys.argv[2:]), "serve": lambda: serve(sys.argv[2:]), "direct": direct, "uninstall": uninstall, "restart": restart}; begin("host.py " + f); f_[f](); finish("host.py " + f)
