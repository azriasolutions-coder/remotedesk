# TEST ONLY. A computer with nobody at it: two-factor on, nobody signed in, no network when the service starts, a user who signs out while somebody is
# connected, a service that ends by force, a network that goes away, a long quiet time. The start here is a STAND-IN: Windows itself is not started again
from nobody import *
import base64
MARK = []; FULL = WHO.startswith("out")
def mark(name): MARK.append([round(time.time(), 1), name]); print(time.strftime("%H:%M:%S"), "MARK", name, flush=True)
def two_factor(i):
    # in the form the program keeps it: sealed with the key of this computer. Made here at run time, handed on only sealed, never printed
    from nacl.secret import SecretBox
    key = ps("(Get-ItemProperty 'HKLM:\\SOFTWARE\\Microsoft\\Cryptography').MachineGuid").strip().encode()[:32].ljust(32, b"\0"); s = secrets.token_bytes(20); shown = base64.b32encode(s).decode(); mask(shown)
    kept = b"00" + base64.b64encode(b"\x01" + bytes(SecretBox(key).encrypt(s, secrets.token_bytes(24)))); v = json.dumps({"name": i, "secret": list(kept), "digits": 6, "created_at": int(time.time() * 1000)})
    sh([EXE, "--option", "2fa", v]); time.sleep(3); back = sh([EXE, "--option", "2fa"])[1]
    result("two-factor is switched on here", '"digits":6' in back.replace(" ", ""), "%d characters kept" % len(back)); return shown
def another_user():
    # the user of the computer. The user of the test machine itself is hidden from the sign-in page and stays disconnected, because the test runs there
    up = "Aa1" + "".join(secrets.choice(ab) for _ in range(9)); mask(up)
    made = [sh(["net", "user", "rdtest", up, "/add", "/y"])[0], sh(["net", "localgroup", "Administrators", "rdtest", "/add"])[0]]; sid = ps("(Get-LocalUser rdtest).SID.Value").strip(); me = os.environ["COMPUTERNAME"]
    for u in ps("Get-LocalUser | ? Enabled | % Name").split("\n"):
        if u.strip() not in ("", "rdtest"): sh(r'reg add "HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Winlogon\SpecialAccounts\UserList" /v "%s" /t REG_DWORD /d 0 /f' % u.strip())
    k = r"HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Authentication\LogonUI"
    for n, v in (("LastLoggedOnUser", ".\\rdtest"), ("LastLoggedOnSAMUser", me + "\\rdtest"), ("LastLoggedOnUserSID", sid), ("SelectedUserSID", sid)): sh(["reg", "add", k, "/v", n, "/t", "REG_SZ", "/d", v, "/f"])
    # the first sign-in of a new user shows a page of Windows about privacy and an animation. Both are switched off by their own policies, nothing is accepted
    sh(r'reg add "HKLM\SOFTWARE\Policies\Microsoft\Windows\OOBE" /v DisablePrivacyExperience /t REG_DWORD /d 1 /f'); sh(r'reg add "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System" /v EnableFirstLogonAnimation /t REG_DWORD /d 0 /f')
    result("test computer: a user of its own", made == [0, 0] and sid.startswith("S-1-5-21"), made); return up
def facts():
    # read from the installed system: does Windows start it by itself, does anything have to be there before it, what does Windows do when it ends
    k = ps("$k=Get-ItemProperty HKLM:\\SYSTEM\\CurrentControlSet\\Services\\RemoteDesk; \"$($k.Start)|$([int]$k.DelayedAutostart)|$($k.DependOnService -join ',')|$($k.DependOnGroup -join ',')|$($k.ObjectName)|$($k.ImagePath)\"").strip()
    p = k.split("|"); result("installed: Windows starts the service by itself at every start, without delay", p[:2] == ["2", "0"], k); result("installed: the service waits for no other service", p[2:4] == ["", ""], p[2:4]); result("installed: runs as the system, so nobody has to sign in", p[4] == "LocalSystem", p[4:])
    f = sh("sc qfailure RemoteDesk")[1]; result("installed: Windows starts the service again when it ends by force", "RESTART" in f, f)
    result("this computer: how Windows shuts down and starts (information)", None, ps("$p='HKLM:\\SYSTEM\\CurrentControlSet\\Control\\Session Manager\\Power'; \"Fast Startup value: $((Get-ItemProperty $p -EA Ignore).HiberbootEnabled)\"; powercfg /a"))
def prepare_alone():
    prepare(); facts(); d = json.load(open("creds.json")); d["up"] = another_user(); d["totp"] = two_factor(d["id"])
    # off as shipped. Without it a terminal is refused for that reason and nothing is said about a computer with nobody at it (01.01)
    sh([EXE, "--option", "enable-terminal", "Y"]); time.sleep(3); o = sh([EXE, "--option", "enable-terminal"])[1].strip(); result("terminal switched on for this test", o == "Y", o)
    # a second start of the service, so that what was set is read from the disk as after a start of the computer
    sh("net stop RemoteDesk"); time.sleep(2); sh("net start RemoteDesk"); time.sleep(10); result("two-factor is still on after the service started again", '"digits":6' in sh([EXE, "--option", "2fa"])[1].replace(" ", ""), ""); json.dump(d, open("creds.json", "w"))
def net(on):
    # takes the network away from our program on this computer, in both directions, and gives it back
    if not hasattr(net, "made"):
        net.made = True; print(ps("Set-NetFirewallProfile -All -Enabled True -DefaultInboundAction Allow -DefaultOutboundAction Allow"))
        for d in ("in", "out"): sh('netsh advfirewall firewall add rule name=rdcut dir=%s action=block enable=no program="%s"' % (d, EXE))
    print("network", on, sh("netsh advfirewall firewall set rule name=rdcut new enable=%s" % ("no" if on else "yes"))[1], flush=True)
def state(): return console(), sorted(x[0] + " " + x[1].rsplit(" ", 1)[-1] for x in procs())
def until(what, limit):
    t = time.time()
    while time.time() - t < limit:
        s = state()
        if what(s): return s, int(time.time() - t)
        time.sleep(3)
    return None, limit
def nobody_at_the_screen(s): return s[0][0] is not None and not s[0][1] and "%d --server" % s[0][0] in s[1]
def leave_alone():
    S = {}
    def connected(): ok = fetch("ready-" + WHO, "ready", 1500); result("other computer connected with password and code while somebody was signed in", ok, ""); return ok
    def started():
        # like the first minutes after a start: the service manager of Windows starts it, nobody is signed in, the network is not there yet
        c = console(); print("before:", state(), "\n" + sessions(), flush=True); print("disconnect the screen:", sh("tsdiscon %d" % c[0])); time.sleep(4); net(False); sh("net stop RemoteDesk"); sh("taskkill /F /IM RemoteDesk.exe"); time.sleep(2); left = procs()
        b = sh("sc start RemoteDesk"); mark("started, no network"); s, n = until(nobody_at_the_screen, 60)
        result("STAND-IN for a start: nothing of ours was left, Windows' service manager started it with nobody signed in at the screen", not left and b[0] == 0 and bool(s), "left before: %s, running after %ss: %s" % (left, n, s)); time.sleep(75); net(True); mark("network there"); return bool(s)
    def signed_in():
        s, n = until(lambda s: s[0][1] == "rdtest" and s[0][2] == "Active", 1500); S["in"] = s; result("the user was signed in from the other computer", bool(s), "%s after %ss" % (s, n)); return bool(s)
    def signed_out(): time.sleep(120); mark("signing out"); print(sh("logoff %d" % S["in"][0][0])); s, n = until(nobody_at_the_screen, 90); mark("signed out"); result("the user signed out while the other computer was connected: our program moved to the sign-in page by itself", bool(s), "%s after %ss" % (s, n)); time.sleep(200)
    def by_force(): old = service(); mark("ended by force"); print(sh("taskkill /F /IM RemoteDesk.exe")); s, n = until(lambda s: service().startswith("Running") and nobody_at_the_screen(s), 180); mark("service again"); result("all our processes ended by force with nobody signed in: Windows started the service again", bool(s), "%s, after %ss: %s" % (old, n, s)); time.sleep(200)
    def no_network():
        mark("network away"); net(False)
        try: time.sleep(90)
        finally: net(True); mark("network back")
    def quiet():
        t, last, asked, bad = time.time(), None, 0, []
        while time.time() - t < 60 * 100:
            s = state()
            if s != last: last = s; print(time.strftime("%H:%M:%S"), s, flush=True)
            if not service().startswith("Running"): bad.append(time.strftime("%H:%M:%S"))
            if time.time() - asked > 60:
                asked = time.time()
                if "done-" + WHO in artifacts(): break
            time.sleep(15)
        result("the long quiet time: the service ran all the time and nobody signed in", not bad and nobody_at_the_screen(state()), "%s %s" % (bad[:5], state()))
    def refusals():
        # a refusal counts only if this computer wrote it too
        log = host_log_of(); f, t = log.count("Connection for files refused: this computer is locked"), len(re.findall(r"Terminal session-user authorization failed|Connection for a terminal refused", log))
        line = "nobody signed in: this computer wrote that it refused files"; result(line, f > 0, "%d lines" % f) if f or os.path.exists("done/steps.json") and json.load(open("done/steps.json")).get("files") else not_run(line, "the other side did not ask for files")
        # cab675c, connection.rs 3254: with nobody signed in the terminal is refused before the password is looked at, and no line is written. For the next build of the program (RD-25), here only said
        result("nobody signed in: lines about the refused terminal (information, the program writes none: RD-25)", None, t)
    step("connected", connected); step("started", started, after=["connected"]); step("signed in", signed_in, after=["connected"]); step("signed out", signed_out, after=["signed in"]); step("ended by force", by_force, after=["connected"]); step("network away", no_network, after=["connected"]); step("quiet", quiet, after=["connected"])
    step("times of both computers", compare); step("refusals", refusals); step("guesses", guesses); step("wrong codes", wrong_codes, "done/codes.json")
    log = host_log_of(); keep = json.load(open("creds.json"))["id"]; open("out/host-log.txt", "w", encoding="utf8").write("\n".join(l for l in log.splitlines() if re.search("session|launch|login|error|desktop|regist|refused|closed|2fa|terminal", l, re.I))[-90000:].replace(keep, "<id>"))
def compare():
    # the times of both computers together: when could the other computer really use this one again
    json.dump(MARK, open("out/marks.json", "w")); ok = fetch("done-" + WHO, "done", 300) and os.path.exists("done/timeline.json"); line = json.load(open("done/timeline.json")) if ok else []; at = {n: t for t, n in MARK}; print("marks:", MARK, "\nother computer:", line, flush=True)
    result("the times of the other computer arrived", ok, "%d attempts" % len(line))
    seen = lambda a, b=9e12: [x for x in line if a <= x[0] and x[1] <= b and x[3] == "--connect"]
    for name, text in (("network there", "STAND-IN for a start: reachable once the network was there"), ("signed out", "reachable after the user signed out"), ("service again", "reachable after the service had ended by force"), ("network back", "reachable after the network was away for 90 seconds")):
        t = at.get(name); tried = t and [x for x in seen(t) if x[0] <= t + 110]; g = [x for x in seen(t or 9e12) if x[2] == "accepted"]; s = round(g[0][1] - t) if g else None
        if t and tried: result(text, bool(g) and s <= 150, "accepted %s s later, with the two-factor code" % s if g else "never")
        else: not_run(text, "the other side did not try in these two minutes" if t else "this step did not happen here")
    x = seen(at.get("network away", 9e12) + 3, at.get("network back", 0)); control = "control: without the network it was not reachable"
    result(control, all(y[2] != "accepted" for y in x), x) if x else not_run(control, "the other side did not try while the network was away")
def wrong_codes(path, want=1):
    # RD-22: a wrong code is given only by somebody who has the right password. The version before the repair wrote nothing: the pair "old" has to show that (want=0)
    from datetime import datetime; at = [datetime.strptime(m, "%Y-%m-%d %H:%M:%S.%f %z").timestamp() for m in re.findall(r"\[(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d\.\d+ [+-]\d\d:\d\d)\][^\n]*Login refused: wrong two-factor code", host_log_of())]
    g = json.load(open(path)) if os.path.exists(path) else []; n = [sum(b - 2 <= x <= e + 2 for x in at) for b, e in g]
    result("each wrong two-factor code left one line in the service log" if want else "red control, the version before the repair: a wrong two-factor code left no line", bool(g) and n == [want] * len(g) and len(at) == want * len(g), "wrong codes given: %d, lines at each of these moments: %s, lines in all: %d" % (len(g), n, len(at)))
def old():
    result("other computer connected with password and code while somebody was signed in", fetch("ready-" + WHO, "ready", 1500), ""); wrong_codes("ready/codes.json", 0); i = json.load(open("creds.json"))["id"]
    open("out/host-log.txt", "w", encoding="utf8").write("\n".join(l for l in host_log_of().splitlines() if re.search("login|opened|closed|2fa|refused", l, re.I))[-60000:].replace(i, "<id>"))
def guesses():
    # 7 wrong ones in a minute and 31 in total is what the code says. More than that must not get as far as the password
    log = host_log_of(); g = json.load(open("done/guess.json")) if os.path.exists("done/guess.json") else []; wrong, minute, total = (log.count("Login refused: " + x) for x in ("wrong password", "too many wrong attempts in this minute", "too many wrong attempts in total"))
    result("guessing passwords with nobody signed in is stopped, for a minute and then for good", bool(g) and minute > 0 and total > 0 and wrong <= 31 + 8, "service log: %d wrong, %d stopped for the minute, %d stopped for good" % (wrong, minute, total))
    # the right password after it: this computer itself must have written the refusal, at that very moment
    from datetime import datetime; at = [datetime.strptime(m, "%Y-%m-%d %H:%M:%S.%f %z").timestamp() for m in re.findall(r"\[(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d\.\d+ [+-]\d\d:\d\d)\][^\n]*Login refused: too many wrong attempts in total", log)]
    said = [round(x - g[0][2]) for x in at if g and g[0][2] - 5 <= x <= g[0][3] + 5]; result("after that even the right password is refused, written by this computer at that moment", bool(said), "refused %s seconds after the start of the attempt, the other side read: %s" % (said, g[0][1] if g else "nothing"))
def sign_everybody_out():
    # the whole computer without any user. The agent of the test machine lives in the session of its user and ends with it, so a task of the system does the work and reports by itself
    import shutil
    result("other computer connected with password and code while somebody was signed in", fetch("ready-" + WHO, "ready", 1500), ""); json.dump({"who": WHO, "relay": os.environ["RD_HOST"], "node": shutil.which("node")}, open("C:/rdboot/who.json", "w"))
    for f in ("report.js", "signout.ps1"): shutil.copy(".github/rdtest/boot-report/" + f, "C:/rdboot/" + f)
    print(sh('schtasks /create /f /tn rdout /sc once /st 00:00 /ru SYSTEM /rl highest /tr "powershell -NoProfile -ExecutionPolicy Bypass -File C:\\rdboot\\signout.ps1"')[1], sh("schtasks /run /tn rdout")[1], flush=True); time.sleep(1500)
COLOURS = "import tkinter as t; r = t.Tk(); r.attributes('-fullscreen', True, '-topmost', True); c = t.Canvas(r); c.pack(fill='both', expand=1); w, h = r.winfo_screenwidth() // 24 + 1, r.winfo_screenheight() // 20 + 1; [c.create_rectangle(x * w, y * h, x * w + w, y * h + h, width=0, fill='#%02x%02x%02x' % (x * 10, y * 12, (x * y * 3) % 256)) for x in range(24) for y in range(20)]; r.mainloop()"
def hold():
    # for the phone: a picture with many colours, so that "the picture is there" can be seen on the phone, and the log of what came in
    subprocess.Popen([sys.executable, "-c", COLOURS]); time.sleep(15); from PIL import ImageGrab
    n = len({tuple(v >> 4 for v in c) for _, c in ImageGrab.grab().convert("RGB").resize((256, 192), 0).getcolors(99999)}); result("control: the picture with many colours is on the screen here", n > 300, n)
    ok = fetch("done-" + WHO, "done", 60 * 80); log = host_log_of(); i = json.load(open("creds.json"))["id"]; result("the phone finished", ok, "")
    result("connections that arrived here (information)", None, "%d ended, %d wrong passwords" % (log.count("Connection closed: "), log.count("Login refused: wrong password"))); open("out/host-log.txt", "w", encoding="utf8").write("\n".join(l for l in log.splitlines() if re.search("login|opened|closed|2fa|trusted|refused", l, re.I))[-60000:].replace(i, "<id>"))
if __name__ == "__main__": f_ = {"hold": hold, "prepare": prepare_alone, "seal": lambda: seal_all([WHO]), "leave": old if WHO == "old" else sign_everybody_out if FULL else leave_alone}; begin("alone.py " + sys.argv[1]); f_[sys.argv[1]](); finish("alone.py " + sys.argv[1])
