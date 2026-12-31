# TEST ONLY. Shared helpers. Credentials are created at run time, masked in logs and passed between runners encrypted.
import base64, json, os, secrets, subprocess, sys, time
RUN, REPO = os.environ.get("GITHUB_RUN_ID", ""), os.environ.get("GITHUB_REPOSITORY", "")
FAILED, KNOWN = [], []
PC, POINTS, SAVER = ("win", "win11"), ("points", "points11"), ("saver", "saver11")
def sh(cmd, timeout=120):
    r = subprocess.run(cmd, capture_output=True, timeout=timeout, shell=isinstance(cmd, str))
    return r.returncode, (r.stdout + r.stderr).decode("utf-8", "replace").strip()
def ps(script, timeout=180):
    return sh(["powershell", "-NoProfile", "-NonInteractive", "-Command", "[Console]::OutputEncoding=[Text.Encoding]::UTF8;" + script], timeout)[1]
def mask(v):
    if v not in KNOWN: KNOWN.append(v)
    print("::add-mask::" + v, flush=True)
def without_secrets(s):
    for v in KNOWN: s = s.replace(v, "***") if len(v) > 5 else s
    return s
def bad(): return "wrong-" + secrets.token_hex(4)  # nothing of the right one in it
def read(w, o):
    # everything a window says. The sentence inside a message stands only in the old property "Value": without it this program was blind for every reason (31.12)
    for c in w.descendants():
        v = [c.window_text()]
        if c.element_info.control_type in ("Edit", "Document", "Text"):
            try: v.append(c.legacy_properties().get("Value"))
            except Exception: pass
        o.extend(x for x in dict.fromkeys((y or "").strip() for y in v) if x and x not in o)
AGAIN = "Do you want to enter again?"  # stands inside the window that a wrong password brings, and nowhere else
def reads(s): result("control: this program reads the sentence inside a window", any(AGAIN in x for x in s), s[-12:])
def result(name, ok, evidence=""):
    tag = {True: "PASS", False: "FAIL", None: "INFO"}[ok]
    if ok is False: FAILED.append(name)
    line = "RESULT|%s|%s|%s" % (tag, name, without_secrets(str(evidence)).replace("\r", " ").replace("\n", " ; ")[:700])
    print(line, flush=True)
    os.makedirs("out", exist_ok=True)
    open("out/results.txt", "a", encoding="utf8").write(line + "\n")
def artifacts():
    rc, o = sh(["gh", "api", "repos/%s/actions/runs/%s/artifacts?per_page=100" % (REPO, RUN), "--jq", ".artifacts[].name"])
    if rc: print("artifact list:", o[:160], flush=True)
    return o.split() if rc == 0 else []
def fetch(name, dest, wait=300):
    t = time.time()
    while time.time() - t < wait:
        if name in artifacts():
            rc, o = sh(["gh", "run", "download", RUN, "-R", REPO, "-n", name, "-D", dest])
            if rc == 0: return True
            print("download", name, o[:200])
        time.sleep(25)
    return False
def genkey(who):
    from nacl.public import PrivateKey
    k = PrivateKey.generate(); os.makedirs("pub", exist_ok=True)
    open("priv.key", "wb").write(bytes(k)); open("pub/" + who, "wb").write(bytes(k.public_key))
def seal(who, data):
    from nacl.public import PublicKey, SealedBox
    os.makedirs("creds", exist_ok=True)
    open("creds/" + who, "wb").write(SealedBox(PublicKey(open("pubs/%s/%s" % (who, who), "rb").read())).encrypt(json.dumps(data).encode()))
def unseal(who):
    from nacl.public import PrivateKey, SealedBox
    d = json.loads(SealedBox(PrivateKey(open("priv.key", "rb").read())).decrypt(open("creds/" + who, "rb").read()))
    [mask(v) for v in d.values()]; return d
