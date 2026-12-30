# TEST ONLY. Shared helpers. Credentials are created at run time, masked in logs and passed between runners encrypted.
import base64, json, os, subprocess, sys, time
RUN, REPO = os.environ.get("GITHUB_RUN_ID", ""), os.environ.get("GITHUB_REPOSITORY", "")
FAILED = []
PC, POINTS = ("win", "win11"), ("points", "points11")
def sh(cmd, timeout=120):
    r = subprocess.run(cmd, capture_output=True, timeout=timeout, shell=isinstance(cmd, str))
    return r.returncode, (r.stdout + r.stderr).decode("utf-8", "replace").strip()
def ps(script, timeout=180):
    return sh(["powershell", "-NoProfile", "-NonInteractive", "-Command", "[Console]::OutputEncoding=[Text.Encoding]::UTF8;" + script], timeout)[1]
def mask(v):
    print("::add-mask::" + v, flush=True)
def result(name, ok, evidence=""):
    tag = {True: "PASS", False: "FAIL", None: "INFO"}[ok]
    if ok is False: FAILED.append(name)
    line = "RESULT|%s|%s|%s" % (tag, name, str(evidence).replace("\r", " ").replace("\n", " ; ")[:700])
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
