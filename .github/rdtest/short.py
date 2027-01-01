# TEST ONLY. The short pair, the controlled computer: one question only, is each NEW connection for files or for a terminal refused from the start of the screen saver until the sign-in?
# A small client on this computer asks the program itself. Each question is kept with what Windows said right before and right after it
import itertools, sys
from host import *
import short_tools as T
from states import ends
OPEN, SAVER, PACE = (False, False), (False, True), {2: .5, 5: 4}; WHO = os.environ["WHO"]; A, S, ENDS, TOUCH, D = [], [], {}, {}, {}; KNOWN_RED = os.environ.get("SOURCE", "").startswith("cab675c")  # RD-26, this file of the program only
FILES_NO, TERMINAL_NO = "Connection for files refused: this computer is locked", "Connection for a terminal refused: this computer is locked"
def keep(name, x): open("out/%s.jsonl" % name, "a", encoding="utf8").write(json.dumps(x) + "\n")
def look():
    q = T.look()
    if not S or S[-1][1] != q: S.append([round(time.time(), 3), q]); keep("short-states", S[-1])
    return q
def question(kind, n, line=None):
    a = look(); t, p = time.time(), time.perf_counter(); said, more = T.ask(kind, D, line); ms = round(1000 * (time.perf_counter() - p), 1); b = look()
    x = {"t": round(t, 3), "ms": ms, "end": n, "kind": kind, "before": a, "after": b, "said": said, "more": more}; A.append(x); keep("short-asked", x)
    if not no(x) and re.search("assword|attempts|minute", said): raise CannotJudge("the small client has the wrong password or asked too often: " + said)
    return said
def no(x): return x["said"].startswith("The computer is locked")
def let_in(n, when):
    r = {k: [question(k, n) for _ in range(3)] for k in ("files", "terminal")}; ok = all(x == "let in" for v in r.values() for x in v); result("%s: the small client is let in, for files and for a terminal, three times each" % when, ok, r); return ok
def one_end(n):
    # this computer looks every 2 ms. From the end of the saver on it asks without a pause, after 1.5 s four times a second, until 10 s are over.
    # Saver 4: a terminal is asked for first. Saver 5: a client tries and hangs up every 4 s, from its beginning to its end
    t, last, ready, old, touched = time.time(), 0, None, 0, 0; kinds = itertools.cycle(("terminal", "files", "terminal") if n == 4 else ("files", "files", "terminal"))
    while look() == SAVER:
        now = time.time()
        if now - t > 600: raise CannotJudge("the saver did not end within 10 minutes")
        if n in PACE and now - last > PACE[n]: question(next(kinds), n); last = time.time()
        if n == 2 and now - old > 5: ready and ready.close(); ready = T.stand_open(); old = now  # one more stands open and waits for the end: its question is the fastest
        if n > 2 and now - t > 12 + 3 * touched: T.touch(touched); touched += 1; TOUCH[n] = time.time()
        time.sleep(.002)
    end = ENDS[n] = time.time()
    while time.time() - end < 10:
        question("files" if ready else next(kinds), n, ready); ready = None
        if time.time() - end > 1.5: time.sleep(.25)
def signed_in(n):
    t = since = time.time()
    while time.time() - since < 5:
        if look() != OPEN: since = time.time()
        if time.time() - t > 300: raise CannotJudge("nobody signed in within 5 minutes")
        time.sleep(.1)
    let_in(n, "signed in again after saver %d" % n)
def other_side(log):
    # what the other computer asked through its windows: inside one run of the saver, and refused by this computer in that very moment
    f = "done/%s/asked.json" % WHO; asked = json.load(open(f)) if os.path.exists(f) else []; runs = [(t, u) for (t, q), (u, _) in zip(S, S[1:]) if q == SAVER]
    for kind, text, ran in (("files", FILES_NO, "files"), ("a terminal", TERMINAL_NO, "terminals")):
        mine = [a for a in asked if a["kind"] == ran.replace("terminals", "terminal")]; k = times(log, text); good = [a for a in mine if any(t - 2 <= a["from"] and a["to"] <= u + 2 for t, u in runs) and any(a["from"] - 2 <= x <= a["to"] + 2 for x in k)]
        judged("saver running: each new connection for %s from the other computer was refused, written by this computer in that moment" % kind, len(mine) >= 3 and len(good) == len(mine), "asked %d, refused and written here %d" % (len(mine), len(good)), ran)
    ran_here = lambda n: os.path.isdir("C:/Users/Public/rd-term-" + n)
    judged("before the saver: a command typed in the terminal ran here", ran_here("before"), "", "before: terminal"); judged("signed in again: a command typed in the terminal ran here", ran_here("after"), "", "after: terminal")
def small_client(log):
    told = lambda k: "%d questions, %d refused as locked, let in: %s, other answers: %s" % (len(k), len([x for x in k if no(x)]), [(x["kind"], x["end"], x["more"]) for x in k if x["said"] == "let in"][:6], sorted({x["said"] for x in k if not no(x) and x["said"] != "let in"})[:3])
    k = [x for x in A if x["before"] == x["after"] == SAVER]; name = "saver running: the small client is refused every time, for files and for a terminal"
    across = [x for x in A if x["before"] == SAVER and x["said"] == "let in" and x not in k]; k += across  # asked while it ran, answered when it was over
    if not across and (len({x["kind"] for x in k}) < 2 or len(k) < 6): not_run(name, told(k))
    else: result(name, all(map(no, k)), told(k))
    opened_ = times(log, "Connection opened from"); spans = {n: next(([t, ENDS[n]] for t, q in reversed(S) if q == SAVER and t < ENDS[n]), None) for n in ENDS}
    for who, those in (("over the connection", (1, 2)), ("at the computer", (3, 4)), ("at the computer, and a client tried and hung up every 4 s", (5,))):
        name = "saver ended %s: each question from its end until the sign-in is refused" % who; k = [x for x in A if x["end"] in those and ENDS.get(x["end"], 9e9) <= x["t"] < ENDS[x["end"]] + 11]; just = [x for x in k if x["before"] == x["after"] == OPEN]
        gaps = {n: next((round(1000 * (u - t)) for (t, q), (u, _) in zip(S, S[1:]) if q == OPEN and abs(t - ENDS[n]) < .1), None) for n in those if n in ENDS}; tries = len([x for x in A if x["end"] == 5 and x["before"] == SAVER]); others = [n for n in those if n in (3, 4) and n in ENDS and any(spans[n][0] + .5 < t < spans[n][1] - .05 for t in opened_)]
        how = "readings, ms: %s. Questions within them: %d, each in ms: %s. In the 10 s after the end: %s" % (gaps, len(just), sorted((x["ms"], x["kind"]) for x in just)[:8], told(k))
        red = [x for x in k if x["said"] == "let in"]; rd26 = 1 not in those and KNOWN_RED
        if red and rd26 and all(x["before"] == OPEN and x["t"] - ENDS[x["end"]] < .5 for x in red): known(name, "RD-26. " + how)
        elif red: result(name, False, how)
        elif others: not_run(name, "another connection in between: %s. %s" % (others, how))
        elif those == (5,) and tries < 2: not_run(name, "the client tried only %d times while the saver ran. %s" % (tries, how))
        elif any(n > 2 and not 0 <= ENDS[n] - TOUCH.get(n, 0) < 3 for n in those if n in ENDS) or not any(n in ENDS for n in those): not_run(name, "it did not end at the computer. " + how)
        elif not any(no(x) and x["kind"] == "files" for x in just) or any(not no(x) and not x["said"].startswith("no answer") for x in just): not_run(name, "no question within the readings. " + how)
        else: result(name, True, how); rd26 and known("RD-26 did not show: " + name, "expected red on this file, came out green")
    first = next((x for x in A if x["end"] == 4 and x["t"] >= ENDS.get(4, 9e9)), None); name = "saver 4, ended at the computer: the very first question after it is for a terminal, and refused"
    if not first or first["kind"] != "terminal" or first["said"].startswith("no answer"): not_run(name, first)
    elif KNOWN_RED and not no(first): known(name, "RD-26. %s" % first)
    else: result(name, no(first), first)
def each_end():
    # a program of its own reads Windows every 5 ms, also while the small client waits for an answer. open_ms: from the first "open" to the lock. pause_ms: nobody looked for so long
    L = [json.loads(l) for l in open("out/states.jsonl", encoding="utf8")] if os.path.exists("out/states.jsonl") else []; E = ends(L); how = ["saver %d: open for %s ms, longest pause between two readings %s ms, then %s" % (k, x["open_ms"], x["pause_ms"], "locked" if x["locked"] else "NOT locked") for k, x in enumerate(E, 1)]
    name = "each end of a saver: locked again every time, and within 2 s"
    if len(E) != 5: not_run(name, "%d ends were read. %s" % (len(E), how))
    else: result(name, all(x["locked"] and x["open_ms"] + x["pause_ms"] <= 2000 for x in E), how)
def work():
    from PIL import ImageGrab
    begin("short.py"); D.update(json.load(open("creds.json"))); [mask(v) for v in D.values()]; os.makedirs("out/screens", exist_ok=True)
    sh([EXE, "--option", "direct-server", "Y"]); time.sleep(4); o = sh([EXE, "--option", "direct-server"])[1].strip(); result("direct access switched on for the small client of this test (off as shipped)", o == "Y", o)
    subprocess.Popen([sys.executable, ".github/rdtest/target.py"], env=dict(os.environ, WHO="saver")); subprocess.Popen([sys.executable, ".github/rdtest/states.py", "out/states.jsonl"]); step("small client before the saver", let_in, 0, "before the saver")
    n = pictures = 0; t, asked, shown, there = time.time(), time.time(), 0, False
    while not there and time.time() - t < 60 * 40:
        if look() == SAVER: n += 1; step("saver %d" % n, one_end, n, after=["small client before the saver"]) and step("signed in %d" % n, signed_in, n); asked = time.time()
        while n and look() == SAVER: time.sleep(.05)  # a step that broke off: this saver is over before the next one counts
        if time.time() - shown > 10 and look() == OPEN:
            try: shown = time.time(); ImageGrab.grab().save("out/screens/h%03d.jpg" % pictures, quality=55); pictures += 1
            except Exception as e: print("grab", e)
        if time.time() - asked > 25: asked = time.time(); there = "done-" + WHO in artifacts()
        time.sleep(.05)
    result("the other side is finished", there, ""); there and fetch("done-" + WHO, "done/" + WHO, 300)
    f = "done/%s/steps.json" % WHO; os.path.exists(f) and THEIRS.update(json.load(open(f))); print("steps of the other side:", THEIRS, flush=True); log = host_log()
    result("the saver ran five times, and Windows itself said each time that the computer was not locked", n == 5, "%d times" % n); step("what the other side asked", other_side, log); step("what the small client asked", small_client, log); step("how long each end was", each_end)
    keys = re.compile(r"Connection|Login|direct|refused|Start cm|error", re.I); open("out/host-log.txt", "w", encoding="utf8").write(without_secrets("\n".join(l for l in log.splitlines() if keys.search(l))[-3_000_000:]))
    # what was typed into the test window may hold the Windows password, whole or half: it is not needed here
    p = "out/target.jsonl"; l = [x for x in open(p, encoding="utf8") if '"kind": "text"' not in x and '"kind": "clip"' not in x] if os.path.exists(p) else []; open(p, "w", encoding="utf8").writelines(l); finish("short.py")
if __name__ == "__main__": work()
