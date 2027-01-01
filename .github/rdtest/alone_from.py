# TEST ONLY. The other computer: reaches a computer with nobody at it, always with the password and the two-factor code
import sys; STEP = sys.argv.pop(1)
from win_lib import *
import base64, hashlib, hmac, json, struct
from PIL import ImageChops
os.makedirs("done", exist_ok=True); STEPS["file"] = "done/steps.json"
LOCKED = "The computer is locked. Unlock its screen first"; NOBODY = "No active console user logged on"; ASK = "Verification code"; LINE = []; GUESS = []; CODES = []
def code(shift=0):
    h = hmac.new(base64.b32decode(D["totp"]), struct.pack(">Q", int(time.time()) // 30 + shift), hashlib.sha1).digest(); o = h[19] & 15; return "%06d" % ((struct.unpack(">I", h[o:o + 4])[0] & 0x7fffffff) % 10 ** 6)
def wrong_code():
    near = [code(k) for k in range(-3, 4)]; return next("%06d" % n for n in range(123456, 123999) if "%06d" % n not in near)
def answer(wait=25):
    t = time.time(); texts(); bar = lambda s: re.search("(Show|Hide) toolbar", s) and not re.search("Login error|Password required|Wrong|1 minute later|Too many|%s" % ASK, s)
    while time.time() - t < wait:
        s = " ".join(texts())
        for sign, a in ((LOCKED, "locked"), (NOBODY, "nobody"), (ASK, "code"), ("Wrong password", "wrong"), ("1 minute later", "minute"), ("Too many wrong", "total")):
            if sign in s: return a
        if bar(s):
            time.sleep(3)
            if bar(" ".join(texts())): return "accepted"
        time.sleep(.4)
    return "unknown"
def enter(pw=None, c=None, how="--connect", trust=False):
    # c: a code to give instead of the right one, "stop" = do not give any. Returns what the other computer said last
    b = time.time(); start(how, D["id"], "--password", pw or D["pw"], wait=7); a = answer(); asked = a == "code"
    if asked and c != "stop":
        if trust: print("trust ticked:", click_on("Trust this device")); time.sleep(1); shot("trust")
        t = time.time(); click_on(ASK); time.sleep(.5); typ(c or code()); time.sleep(.5); keyboard.send_keys("{ENTER}"); time.sleep(3); a = answer()
        if c: CODES.append([t, time.time()])  # a wrong one: the service log of the other computer has to show it (RD-22)
    LINE.append([round(b, 1), round(time.time(), 1), a, how, asked]); print(time.strftime("%H:%M:%S"), how, a, "code asked: %s" % asked, [x[:80] for x in texts() if re.search("offline|Failed|rror|timeout|reset", x)][:3], flush=True); return a
def reach(limit):
    t = time.time()
    while time.time() - t < limit:
        if enter() == "accepted": return int(time.time() - t)
        time.sleep(6)
def grab(): return ImageGrab.grab((0, 60, 1024, 720)).convert("RGB")
def changed(a, b):
    # which part of the picture is another one. Measured on the pictures of 30.12: against the sign-in page the page with the clock is 0.39 to 0.53, a signed-in desktop 0.83 to 0.99
    h = ImageChops.difference(a.resize((160, 84)), b.resize((160, 84))).convert("L").histogram(); return sum(h[25:]) / sum(h)
PAGE = []
def sign_in():
    for k in range(2):
        centre(); time.sleep(1); keyboard.send_keys("{SPACE}"); time.sleep(8); shot("sign-in-page-%d" % k); page = grab(); PAGE.append(page); keyboard.send_keys("^a{BACKSPACE}"); typ(D["up"]); time.sleep(1); shot("sign-in-typed-%d" % k); keyboard.send_keys("{ENTER}")
        for _ in range(20):
            time.sleep(8); c = changed(page, grab())  # the first sign-in of a new user takes a while
            if c > .7: shot("signed-in"); return True
        shot("not-signed-in-%d" % k); keyboard.send_keys("{ENTER}"); time.sleep(5)
    return False
def before():
    a = enter(bad()); result("a wrong password is refused and no code is asked", a == "wrong" and not LINE[-1][4], a); reads(texts())
    a = enter(c="stop"); shot("code-asked"); result("the right password alone is not enough: the code is asked", a == "code", a)
    a = enter(c=wrong_code()); shot("code-wrong"); result("a wrong code is refused", a == "code", a)
    a = enter(); shot("in"); result("password and code: accepted", a == "accepted" and LINE[-1][4], a); kill(); os.makedirs("ready", exist_ok=True); json.dump(CODES, open("ready/codes.json", "w")); a == "accepted" and finish("alone_from.py a"); sys.exit(0 if a == "accepted" else 1)
def alone():
    S = {}
    def reachable():
        # the other computer first ends everything of ours and takes its own network away, and that begins only after this program has started. Until that was seen and is over, every answer could still
        # come from the time before (01.01: three steps ran into the time without a network)
        t, gone, n = time.time(), None, None
        while time.time() - t < 1500 and n is None:
            a = enter()
            # only its own word counts: on Windows 11 the code was asked once more while the screen was being taken away, which was no "gone" yet (01.01)
            if a == "unknown" and gone is None and "Remote desktop is offline" in " ".join(texts()): gone = int(time.time() - t); shot("gone")
            elif a == "accepted" and gone is not None: n = int(time.time() - t)
            else: time.sleep(6)
        shot("nobody-signed-in"); result("nobody signed in: gone while the network was away, then reachable with password and code", n is not None, "gone after %ss, back after %ss" % (gone, n)); return n is not None
    def wrong_password(): a = enter(bad()); result("nobody signed in: a wrong password is refused", a == "wrong", a)
    def wrong_two(): a = enter(c=wrong_code()); result("nobody signed in: a wrong code is refused", a == "code" and LINE[-1][4], a)
    def files(): a = enter(how="--file-transfer"); shot("refused-files"); result("nobody signed in: files are refused and the reason is shown", a == "locked", a)
    def terminal_(): a = enter(how="--terminal"); shot("refused-terminal"); result("nobody signed in: a terminal is refused and the reason is shown", a in ("locked", "nobody"), a)
    def signed_in():
        for _ in range(3):
            a = enter(); ok = a == "accepted" and sign_in()
            if ok: break
        result("signed in to Windows from this computer", ok, a); S["was"] = grab(); return ok
    def signed_out():
        # the other computer signs the user out by itself about two minutes after the sign-in. This window stays open meanwhile
        t = time.time(); said = None
        while time.time() - t < 230:
            time.sleep(5); said = said or next((x[:120] for x in texts() if re.search("rror|reset|closed|ended|lost", x)), None)
            if said or PAGE and changed(PAGE[-1], grab()) < .6: time.sleep(10); break
        print("the sign-in page came back, or a message, after", int(time.time() - t), "s", flush=True)
        shot("after-sign-out"); s = answer(8); result("the user signed out while this window was connected (information)", None, "message: %s, window now: %s, part of the picture that is another one: %.2f" % (said, s, changed(S["was"], grab())))
    def again_and_again():
        # the other computer ends our service and takes its network away meanwhile. Without a sign-in it waits 25 minutes for one before it goes on
        t, n = time.time(), 0
        while time.time() - t < (860 if DONE.get("signed in") else 2460): n += enter() == "accepted"; kill(); time.sleep(5)
        result("nobody signed in: reached again and again (information)", None, "%d times" % n)
    def after_quiet(): print("quiet from", time.strftime("%H:%M:%S"), flush=True); time.sleep(1200); a = enter(); shot("after-quiet"); result("20 minutes without any connection, nobody signed in: reachable at the first try", a == "accepted", a); return a == "accepted"
    def stood_still(): centre(); time.sleep(900); shot("after-standing-still"); s = answer(8); x = grab(); keyboard.send_keys("{SPACE}"); time.sleep(6); keyboard.send_keys("a"); time.sleep(4); y = grab(); shot("after-standing-still-key"); result("a window that stood still for 15 minutes is still alive: the picture answers to a key", s == "accepted" and ImageChops.difference(x, y).getbbox() is not None, s)
    def trusted():
        a = enter(trust=True); b = enter(); asked = LINE[-1][4]; shot("trusted"); result("this computer was trusted: afterwards the password is enough", a == "accepted" and b == "accepted" and not asked, "%s, then %s, code asked: %s" % (a, b, asked))
        a = enter(bad()); result("trusted, but a wrong password: refused", a == "wrong", a)
    def guesses(): GUESS.append(guess())
    step("reachable", reachable); step("wrong password", wrong_password); step("wrong code", wrong_two); step("files", files); step("terminal", terminal_); step("signed in", signed_in); step("signed out", signed_out, after=["signed in"]); step("again and again", again_and_again)
    step("after the quiet", after_quiet); step("stood still", stood_still, after=["after the quiet"]); step("trusted", trusted); step("guessing", guesses)
def guess():
    # somebody who only knows the ID tries passwords while nobody is at the computer. The service log on the other side is the judge:
    # the window with "Too many wrong attempts" was not read by this program on 29.12 (the pictures show it, the answer was "accepted" and "unknown")
    n, said, t, row = 0, [], time.time(), 0; a = first_try("Bad0x")
    while time.time() - t < 1080 and a != "total" and row < 4:
        if a == "wrong": n += 1; row = 0; a = next_try("Bad%dx" % n); continue
        said.append(a); row += 1; print(time.strftime("%H:%M:%S"), "tried", n, a, flush=True); time.sleep(20); a = first_try("Bad%dx" % n)
    shot("guessed"); r = time.time(); b = enter(); shot("guessed-then-right"); e = time.time(); result("guessing passwords, nobody signed in (information, the service log decides)", None, "%d wrong, then: %s, last: %s, the right password after it: %s" % (n, sorted(set(said)), a, b)); json.dump({"wrong": n, "right after": b, "from": r, "to": e}, open("out/guessed.json", "w")); return n, b, r, e
def out():
    # is the other machine still there once its last user has gone? Only its own report can say so. Without a report nothing is said about our program
    t, good, seen = time.time(), None, []; time.sleep(60)
    while time.time() - t < 900:
        a = enter(); good = good or (a == "accepted" and any(re.fullmatch("%s-report-[1-9]" % WHO, x) for x in artifacts()) and int(time.time() - t))
        if good: shot("no-user-at-all"); break
        time.sleep(15)
    for x in sorted(artifacts()):
        if x.startswith(WHO + "-report-") and fetch(x, "reports/" + x, 60): s = open("reports/%s/state.txt" % x, encoding="utf-8-sig").read(); seen.append(x[-1]); print("=====", x, "\n" + s, flush=True)
    late = [x for x in seen if x != "0"]; result("control: the task of the system can report", "0" in seen, seen)
    if good or late: result("STAND-IN for a start, every user signed out: reachable with password and code", bool(good), "after %ss, reports of the other computer: %s" % (good, seen))
    else: result("every user signed out: cannot be tested here", None, "the test machine sent no report after its last user had gone, so it is not known whether it was still there")
begin("alone_from.py " + STEP); {"a": before, "b": out if WHO.startswith("out") else alone}[STEP](); kill()
json.dump(LINE, open("done/timeline.json", "w")); json.dump(GUESS, open("done/guess.json", "w")); json.dump(json.load(open("ready/codes.json")) + CODES, open("done/codes.json", "w")); json.dump(LINE, open("out/timeline.json", "w")); finish("alone_from.py " + STEP)
