# TEST ONLY. Shared helpers. Credentials are created at run time, masked in logs and passed between runners encrypted.
import ast, base64, json, os, re, secrets, shutil, subprocess, sys, time, traceback, types
RUN, REPO = os.environ.get("GITHUB_RUN_ID", ""), os.environ.get("GITHUB_REPOSITORY", "")
FAILED, KNOWN = [], []
PC, POINTS, SAVER, SHORT, CLOSED = ("win", "win11"), ("points", "points11"), ("saver", "saver11"), ("short", "short11"), ("closed", "closed11")
LOCKS = PC + POINTS + SAVER + SHORT + CLOSED  # where the lock of Windows is looked at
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
def note(tag, name, evidence=""):
    line = "RESULT|%s|%s|%s" % (tag, name, without_secrets(str(evidence)).replace("\r", " ").replace("\n", " ; ")[:700])
    print(line, flush=True)
    os.makedirs("out", exist_ok=True)
    open("out/results.txt", "a", encoding="utf8").write(line + "\n")
def result(name, ok, evidence=""):
    if ok is False: FAILED.append(name)
    SAID.append(name); note({True: "PASS", False: "FAIL", None: "INFO"}[ok], name, evidence)
# A step that breaks off is reported and the next one begins. Every line a step could have said and did not is written down as NOT RUN, which is red, so that nothing is lost in silence
SAID, DONE, STEPS = [], {}, {}
class CannotJudge(Exception): "the test does not know what it sees, or what this step begins with is not there. That says nothing about the program: its lines are NOT RUN, with this reason"
def known(name, why): SAID.append(name); note("KNOWN", name, why)  # red for a reason that is known and ruled on, for one file of the program only. The judge names it and does not count it as red
def not_run(name, why): FAILED.append("not run: " + name); SAID.append(name); note("NOT RUN", name, why)
def shape(a, fmt=False):
    # how the name of a line looks: (to read, as a pattern). What is only known at run time stands for any text
    if isinstance(a, ast.Constant): t = re.split(r"%[-\d.]*[sdrfx]", str(a.value)) if fmt else [str(a.value)]; return "...".join(t), ".*".join(map(re.escape, t))
    if isinstance(a, ast.BinOp) and isinstance(a.op, ast.Mod): return shape(a.left, True)
    if isinstance(a, ast.BinOp) and isinstance(a.op, ast.Add): x, y = shape(a.left, fmt), shape(a.right, fmt); return x[0] + y[0], x[1] + y[1]
    if isinstance(a, ast.IfExp): x, y = shape(a.body, fmt), shape(a.orelse, fmt); return x[0] + " / " + y[0], "(?:%s|%s)" % (x[1], y[1])
    return "...", ".*"
TREES = {}
def source(f):
    c = f.__code__; n = c.co_filename
    if n not in TREES: TREES[n] = ast.parse(open(n, encoding="utf8").read())
    return next(x for x in ast.walk(TREES[n]) if isinstance(x, ast.FunctionDef) and x.name == f.__name__ and x.lineno == c.co_firstlineno)
def lines_of(f, seen=()):
    # every line a step can say, read from its source and from that of the helpers it calls
    o = []
    for n in ast.walk(source(f)):
        if not isinstance(n, ast.Call) or not isinstance(n.func, ast.Name): continue
        g = f.__globals__.get(n.func.id)
        if n.func.id in ("result", "judged"): o.append(shape(n.args[0]))
        elif isinstance(g, types.FunctionType) and g is not f and os.path.dirname(g.__code__.co_filename) == os.path.dirname(f.__code__.co_filename) and n.func.id not in seen + ("step", "not_run", "note"): o += lines_of(g, seen + (f.__name__,))
    return [x for x in dict.fromkeys(o) if x[1].replace(".*", "")]
def step(name, f, *a, after=()):
    # after: steps without which this one would say nothing
    n = len(SAID); why = [x for x in after if not DONE.get(x)]; why = why and "it needs: " + ", ".join(why); DONE[name] = False
    if not why:
        try: DONE[name] = f(*a) is not False; why = "the step ended before it"
        except CannotJudge as e: why = str(e); print("%s: %s" % (name, why), flush=True)
        except Exception as e: traceback.print_exc(); why = "the step broke off: %s: %s" % (type(e).__name__, e); result("step without a break: " + name, False, why)
    for text, p in lines_of(f):
        if not any(re.fullmatch(p, x, re.S) for x in SAID[n:]): not_run(text, why)
    if not DONE[name] and len(SAID) == n: not_run("step: " + name, why)  # a step without lines of its own is not lost either
    if STEPS.get("file"): os.makedirs(os.path.dirname(STEPS["file"]), exist_ok=True); json.dump(DONE, open(STEPS["file"], "w"))  # for the computer on the other side
    return DONE[name]
def begin(name): note("BEGIN", name)
def finish(name): note("END", name, "failed or not run: %d" % len(FAILED)); print("failed checks:", FAILED, flush=True)
def artifacts():
    rc, o = sh(["gh", "api", "repos/%s/actions/runs/%s/artifacts?per_page=100" % (REPO, RUN), "--jq", ".artifacts[].name"])
    if rc: print("artifact list:", o[:160], flush=True)
    return o.split() if rc == 0 else []
TRIES = [0]
def fetch(name, dest, wait=300):
    t = time.time()
    while time.time() - t < wait:
        if name in artifacts():
            for _ in range(3):  # each try into a folder of its own: gh does not write over what a broken download left behind
                TRIES[0] += 1; d = "fetched/%d" % TRIES[0]; rc, o = sh(["gh", "run", "download", RUN, "-R", REPO, "-n", name, "-D", d])
                if rc == 0: shutil.copytree(d, dest, dirs_exist_ok=True); return True
                print("download", name, o[:200], flush=True); time.sleep(4)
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
