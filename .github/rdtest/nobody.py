# TEST ONLY. The controlled computer with nobody signed in. Same steps for our program and for the unmodified upstream one ("up").
from host import *
WHO = os.environ["WHO"]; UP = WHO.startswith("up"); BOOT = WHO.endswith("boot"); NAME = "RustDesk" if UP else "RemoteDesk"
EXE = r"C:\Program Files\%s\%s.exe" % (NAME, NAME); CFG = CFG.replace("RemoteDesk", NAME); ab = string.ascii_letters + string.digits
def service(): return ps("$s=Get-CimInstance Win32_Service -Filter \"Name='%s'\"; if($s){$s.State+'|'+$s.StartMode+'|'+$s.StartName}" % NAME)
def procs(): return [l.split("|", 1) for l in ps("Get-CimInstance Win32_Process -Filter \"Name='%s.exe'\" | %% { [string]$_.SessionId+'|'+$_.CommandLine }" % NAME).splitlines() if "|" in l]
def sessions(): return sh("query session")[1]
def console():
    # id, user and state of the session that is on the screen now
    l = next((l for l in sessions().splitlines() if "console" in l.lower()), ""); m = re.match(r"^[ >]?console\s+(\S*?)\s*(\d+)\s+(\S+)", l); return (int(m[2]), m[1], m[3]) if m else (None, "", l)
def prepare():
    os.makedirs("out", exist_ok=True); sh("sc query"); f = "exe\\up.exe" if UP else "exe\\RemoteDesk-install.exe"
    subprocess.run([f, "--silent-install"], timeout=300); t = time.time()
    while time.time() - t < 240 and not service().startswith("Running"): time.sleep(3)
    result("service running and automatic", service().startswith("Running|Auto"), service()); time.sleep(15)
    if UP:
        # our own server, so the public one of the upstream project is not used. The key is the public one that every copy of our program carries
        for k, v in (("custom-rendezvous-server", os.environ["RD_HOST"]), ("key", os.environ["RD_KEY"])): sh([EXE, "--option", k, v])
        time.sleep(12); print("server set:", sh([EXE, "--option", "custom-rendezvous-server"])[1])
    i = None
    for _ in range(20):
        m = re.search(r"\b\d{6,12}\b", sh([EXE, "--get-id"], 60)[1]); i = m and m[0]
        if i: break
        time.sleep(3)
    mask(i or "none"); pw = "".join(secrets.choice(ab) for _ in range(17)) + "7aZ"; mask(pw); result("password set", "Done" in sh([EXE, "--password", pw], 90)[1], "ID found: %s" % bool(i))
    # off by default, as shipped. Without it every terminal would be refused for this reason
    sh([EXE, "--option", "enable-terminal", "Y"]); time.sleep(3); o = sh([EXE, "--option", "enable-terminal"])[1].strip(); result("terminal switched on for this test", o == "Y", o)
    k = r"HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System"
    for n, v in (("DisableCAD", 1), ("dontdisplaylastusername", 0), ("HideFastUserSwitching", 0)): sh('reg add "%s" /v %s /t REG_DWORD /d %d /f' % (k, n, v))
    osw = "Aa1" + "".join(secrets.choice(ab) for _ in range(13)); mask(osw); result("throwaway Windows password", sh(["net", "user", os.environ["USERNAME"], osw])[0] == 0, "")
    # after a restart this computer must stop at the sign-in page, like a home computer with a password
    print(sh(r'reg add "HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Winlogon" /v AutoAdminLogon /t REG_SZ /d 0 /f')[1])
    json.dump({"id": i, "pw": pw, "os": osw}, open("creds.json", "w"))
def stay():
    # stays connected to the relay for hours, touches nothing. The other computer is the witness of the relay going away and coming back
    t = time.time()
    while time.time() - t < 60 * 325 and "done-" + WHO not in artifacts(): print(time.strftime("%H:%M:%S"), service(), flush=True); time.sleep(170)
    log = host_log_of(); open("out/host-log.txt", "w", encoding="utf8").write("\n".join(l for l in log.splitlines() if re.search("regist|latency|rendezvous|connect|error|timeout", l, re.I))[-80000:].replace(json.load(open("creds.json"))["id"], "<id>"))
    result("service still running", service().startswith("Running"), service())
def leave():
    ok = fetch("ready-" + WHO, "ready", 1200); result("other computer connected while somebody was signed in", ok, ""); c = console(); print("screen session before:", c, "\n" + sessions(), flush=True)
    if BOOT:
        import shutil
        json.dump({"who": WHO, "name": NAME, "id": json.load(open("creds.json"))["id"], "relay": os.environ["RD_HOST"], "node": shutil.which("node")}, open("C:/rdboot/who.json", "w"))
        for f in ("report.js", "report.ps1"): shutil.copy(".github/rdtest/boot-report/" + f, "C:/rdboot/" + f)
        print(sh('schtasks /create /f /tn rdboot /sc onstart /ru SYSTEM /rl highest /tr "powershell -NoProfile -ExecutionPolicy Bypass -File C:\\rdboot\\report.ps1"')[1], sh("schtasks /run /tn rdboot")[1], flush=True)
        ok = fetch("boot-%s-before" % WHO, "before", 240); result("control: the startup task can upload its report", ok, open("C:/rdboot/upload.log").read()[-200:] if os.path.exists("C:/rdboot/upload.log") else "no log")
        print(open("before/state.txt", encoding="utf-8-sig").read() if ok else "", flush=True); open("C:/rdboot/restarting", "w").write("x")
    if BOOT: print("start type before the restart:", service(), "last start:", ps("(Get-CimInstance Win32_OperatingSystem).LastBootUpTime"), flush=True); print(sh("shutdown /r /f /t 5"), flush=True); time.sleep(300); return
    print("disconnect the screen:", sh("tsdiscon %d" % c[0]), flush=True); t, seen, last, asked = time.time(), [], None, time.time()
    # like after a restart: the service itself starts while nobody is signed in on the screen
    time.sleep(4); a = sh("net stop " + NAME); time.sleep(2); left = procs(); b = sh("net start " + NAME); result("service stopped and started again with nobody signed in", a[0] == 0 and b[0] == 0 and not [p for p in left if "--serv" in p[1]], "left while stopped: %s" % left)
    while time.time() - t < 60 * 25:
        s = console(); p = sorted(x[0] + " " + x[1].rsplit(" ", 1)[-1] for x in procs()); k = (s, tuple(p))
        if k != last: last = k; seen.append((int(time.time() - t), s, p)); print(int(time.time() - t), "s. screen session:", s, "processes:", p, flush=True)
        if time.time() - asked > 40:
            asked = time.time()
            if "done-" + WHO in artifacts(): break
        time.sleep(4)
    empty = [x for x in seen if x[1][0] is not None and x[1][0] != c[0] and not x[1][1]]
    result("the screen was at the sign-in page with nobody signed in", bool(empty), empty[:1])
    result("our program moved to that session by itself" if not UP else "the upstream program moved to that session by itself", any(q == "%d --server" % x[1][0] for x in empty for q in x[2]), "")
    result("the user was signed in again from the other computer", bool(empty) and any(x[1][1] and x[0] > empty[0][0] for x in seen), seen[-1:])
    log = host_log_of(); open("out/host-log.txt", "w", encoding="utf8").write("\n".join(l for l in log.splitlines() if re.search("session|launch|login|error|desktop|prelogin", l, re.I))[-60000:].replace(json.load(open("creds.json"))["id"], "<id>"))
def host_log_of(): return "".join(open(p, encoding="utf8", errors="replace").read() for p in glob.glob(CFG + "/log/**/*.log", recursive=True))
if __name__ == "__main__": {"prepare": prepare, "seal": lambda: seal_all([WHO]), "leave": leave, "stay": stay}[sys.argv[1]](); print("failed checks:", FAILED)
