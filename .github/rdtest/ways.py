# TEST ONLY. The controlled computer: which ways in are open with the shipped defaults, and after the owner switches them on.
import http.server, socket, threading
from host import *
WHO = os.environ["WHO"]; NEW = WHO != "old"; UPG = WHO == "up"; PUB = "C:/Users/Public"
KEYS = ["enable-terminal", "enable-tunnel", "enable-camera", "allow-remote-config-modification", "enable-lan-discovery"]
def grab(n):
    from PIL import ImageGrab
    os.makedirs("out/screens", exist_ok=True)
    try: ImageGrab.grab().save("out/screens/%s.jpg" % n, quality=60)
    except Exception as e: print("grab", e)
def option(k): return sh([EXE, "--option", k])[1].strip()
def lan_probe():
    # the question a stranger on the same network sends: "who is here?" (rendezvous.proto, message 22, cmd = ping)
    ip = [i[4][0] for i in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET) if not i[4][0].startswith("127.")][0]
    body = b"\x0a\x04ping"; msg = b"\xb2\x01" + bytes([len(body)]) + body
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.bind((ip, 0)); s.settimeout(3)
    for _ in range(3):
        s.sendto(msg, (ip, 21119))
        try: d = s.recvfrom(2048)[0]
        except (socket.timeout, OSError): continue
        return {"answered": True, "id": json.load(open("creds.json"))["id"].encode() in d, "computer name": socket.gethostname().encode().lower() in d.lower(), "user name": os.environ["USERNAME"].encode().lower() in d.lower()}
    return {"answered": False}
def lan(phase, want):
    # control: the listener is there in both cases, only the answer changes
    up = "21119" in ps("(Get-NetUDPEndpoint -LocalPort 21119 -EA Ignore).LocalPort"); r = lan_probe()
    result("%s: %s" % (phase, "network discovery answers with ID, computer and user name" if want else "network discovery does not answer"), up and r["answered"] == want and (not want or all(r.values())), "listener present: %s, %s" % (up, r))
def local_cfg():
    p = os.environ["APPDATA"] + "/RemoteDesk/config/RemoteDesk_local.toml"; t = open(p, encoding="utf8", errors="replace").read() if os.path.exists(p) else ""
    return {l.split("=")[0].strip(): l.split("=", 1)[1].strip()[:60] for l in t.splitlines() if "=" in l and not re.search("wm_|size|pos|flutter|peer-sorting|last", l)}
def all_cfg():
    o = ps("Get-Content '%s\\config\\RemoteDesk2.toml' -EA Ignore" % CFG); c = {"service: " + l.split("=")[0].strip(): l.split("=", 1)[1].strip()[:60] for l in o.splitlines() if "=" in l and not re.search("rendezvous|nat_type|serial|key|local-ip", l)}
    c.update(local_cfg()); return c
def items():
    # what can be read in the windows of our program, with its place on the screen
    from pywinauto import Desktop
    r = []
    for w in Desktop(backend="uia").windows():
        try:
            if w.class_name().startswith("FLUTTER"): r += [((c.window_text() or "").strip(), c.rectangle()) for c in w.descendants()]
        except Exception: pass
    return r
def rows(): items(); time.sleep(2); return [q for t, q in items() if t.lower() in ("light", "dark", "follow system")]
def program(): return hashlib.sha256(open(APP + "\\libremotedesk.dll", "rb").read()).hexdigest()[:16] if os.path.exists(APP + "\\libremotedesk.dll") else "none"
def put(folder):
    subprocess.run([folder + "\\RemoteDesk-install.exe", "--silent-install"], timeout=400); t = time.time()
    while time.time() - t < 150 and not svc().startswith("Running"): time.sleep(2)
    result("service running", svc().startswith("Running"), "%s, from %s" % (svc()[:12], folder)); time.sleep(8)
def upgrade(i):
    # the new file over the previous one, by clicking in its window like a person. No setting is touched before or after
    was = program(); lan("previous version", True); result("options in the previous version", None, {k: option(k) for k in KEYS})
    gui_install(he=False); t = time.time()
    while time.time() - t < 180 and (program() in (was, "none") or not svc().startswith("Running")): time.sleep(3)
    time.sleep(15); now = program(); result("new file installed over the previous one from the window", now not in (was, "none") and svc().startswith("Running"), "program %s before, %s after, service %s" % (was, now, svc()[:12]))
    if now == was: put("exe")
    result("same ID after the upgrade", get_id() == i, ""); result("what was saved before the upgrade is still there", None, sorted(all_cfg()))
def prepare():
    os.makedirs("out", exist_ok=True); calm(); put("exe-old" if UPG else "exe")
    i = get_id(); mask(i or "none"); ab = string.ascii_letters + string.digits; pw = "".join(secrets.choice(ab) for _ in range(17)) + "7aZ"; mask(pw)
    result("password set", "Done" in sh([EXE, "--password", pw])[1], ""); nonce = secrets.token_hex(12)
    json.dump({"id": i, "pw": pw, "nonce": nonce}, open("creds.json", "w"))
    if UPG: upgrade(i)
    result("options as shipped", None, {k: option(k) for k in KEYS})
    lan("shipped", not NEW)
    # the settings window of the controlled computer, left open for the remote click sweep
    from pywinauto import Desktop, mouse
    from ctypes import windll
    subprocess.Popen([EXE]); time.sleep(20)
    for _ in range(12):
        if [t for t, _ in items() if len(t) > 3]: break
        time.sleep(6)
    for w in Desktop(backend="uia").windows():
        try:
            if w.class_name().startswith("FLUTTER"): w.maximize(); w.set_focus()
        except Exception as e: print("window", e)
    time.sleep(3); items(); time.sleep(2); L = items(); print([x[0][:30] for x in L if x[0]][:40]); grab("settings-0")
    # the settings button beside "minimize" has no readable name
    for k in range(3):
        mouse.click(coords=(windll.user32.GetSystemMetrics(0) - 95, 14)); time.sleep(6 + 10 * k); r = rows(); grab("settings-1")
        if len(r) >= 2: break
    print([(x[0][:30], x[1].left, x[1].top) for x in items() if x[0]][:60])
    result("settings window open for the remote click test", len(r) >= 2, [(q.left, q.top, q.right, q.bottom) for q in r])
    os.makedirs("creds", exist_ok=True)
    json.dump({"x": min(q.left for q in r) + 12, "top": min(q.top for q in r) + 8} if len(r) >= 2 else {}, open("creds/spot.json", "w"))
    json.dump(all_cfg(), open("cfg-a.json", "w"))
def hold(name, minutes=22):
    t, n, w11 = time.time(), 0, is11()
    while time.time() - t < 60 * minutes:
        n += 1; grab("%s-%03d" % (name, n)); time.sleep(6)
        if w11: sh("taskkill /F /IM wsl.exe")
        if n % 6 == 0 and name in artifacts(): return True
    return False
def check(phase, before, want):
    # want: is this way in expected to be open now?
    a = json.load(open(before)); b = all_cfg(); ch = {k: "%s -> %s" % (a.get(k), b.get(k)) for k in set(a) | set(b) if a.get(k) != b.get(k)}
    # "nothing changed" counts only when there was something to click on: the settings window open, before the clicks and still now
    before_ok, still = bool(json.load(open("creds/spot.json"))), len(rows()); grab(phase + "-after-clicks")
    result("%s: remote clicks %s settings on this computer" % (phase, "change" if want["config"] else "do not change"), before_ok and bool(ch) == want["config"] and (want["config"] or still >= 2), "%s, settings window open before: %s, rows still on the screen: %d" % (ch, before_ok, still))
    ran = os.path.exists("%s/term%s" % (PUB, phase[:2])); result("%s: a command typed in the remote terminal %s here" % (phase, "ran" if want["ways"] else "did not run"), ran == want["ways"], "folder made by the command: %s" % ran)
def server():
    n = json.load(open("creds.json"))["nonce"].encode()
    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(s): s.send_response(200); s.end_headers(); s.wfile.write(n)
        def log_message(s, *a): print("tunnel target asked", flush=True)
    threading.Thread(target=http.server.HTTPServer(("127.0.0.1", 8099), H).serve_forever, daemon=True).start()
def serve_a():
    server(); result("other computer finished with the shipped defaults", hold("shipped-" + WHO), "")
    # the settings page is blocked for remote clicks by default in both files, so its control is the second part
    check("shipped", "cfg-a.json", {"config": False, "ways": not NEW})
    for k in KEYS: sh([EXE, "--option", k, "Y"])
    time.sleep(3); o = {k: option(k) for k in KEYS}; result("owner can switch them on", all(v == "Y" for v in o.values()), o); lan("on", True); json.dump(all_cfg(), open("cfg-b.json", "w"))
def serve_b():
    server(); result("other computer finished with everything on", hold("on-" + WHO), ""); check("on", "cfg-b.json", {"config": True, "ways": True})
    for k in KEYS: sh([EXE, "--option", k, "N"])
    time.sleep(3); o = {k: option(k) for k in KEYS}; result("and off again", all(v == "N" for v in o.values()), o)
    log = host_log(); open("out/host-log.txt", "w", encoding="utf8").write("\n".join(l for l in log.splitlines() if re.search("terminal|tunnel|camera|login|permission|port.forward", l, re.I)).replace(json.load(open("creds.json"))["id"], "<id>"))
if __name__ == "__main__":
    {"prepare": prepare, "seal": lambda: seal_all([WHO]), "serve_a": serve_a, "serve_b": serve_b}[sys.argv[1]](); print("failed checks:", FAILED)
