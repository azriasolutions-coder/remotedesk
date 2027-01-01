# TEST ONLY. The phone keeps the password of a computer: sealed on the disk, opened with the screen lock of the phone, never in the former way.
# Two-factor is on at the computer. The files of the app are read as root of the emulator. Only their form is printed, never what is in them.
# 01.01: what the phone tells about its windows leaves out some titles ("Wrong password", "Connection error") and the names of fields. So each window is known by a text that was really seen there,
# and the picture of the computer by its many colours: the pattern of alone.py has about 500, no other picture of the phone had more than 53 (41 pictures, keyboards and windows too)
import hashlib, hmac, base64, html, io, json, os, re, struct, subprocess, time, tomllib
from common import *
from PIL import Image, ImageChops
D = unseal("keep"); N = [0]; U = [0]; LIST = [True]; P = "com.azriasolutions.remotedesk"; HOME = "/data/data/" + P; PIN = "2580"; os.makedirs("out/screens", exist_ok=True)
def adb(*a, t=90): return sh(["adb", *a], t)[1]
def picture(): return Image.open(io.BytesIO(subprocess.run(["adb", "exec-out", "screencap", "-p"], capture_output=True, timeout=60).stdout)).convert("RGB")
def shot(name):
    N[0] += 1
    try: picture().resize((432, 960)).save("out/screens/k%02d-%s.jpg" % (N[0], name), quality=70)
    except Exception as e: print("shot", e)
def ui():
    # only a list that was written now. If the phone cannot write one, the file of the time before is still there, and that one is not an answer
    for _ in range(3):
        said_ = adb("shell", "uiautomator dump /sdcard/u.xml"); LIST[0] = "dumped to" in said_
        if LIST[0]: break
        print("no list of texts:", said_.strip()[:120], flush=True); time.sleep(2)
    d = adb("exec-out", "cat", "/sdcard/u.xml") if LIST[0] else ""; o = []
    for m in re.finditer(r"<node[^>]*?>", d):
        s = " ".join(html.unescape(x) for x in re.findall(r' (?:text|content-desc|hint)="([^"]+)"', m[0])); b = re.search(r'bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', m[0])
        if b and s: o.append((s, tuple(map(int, b.groups()))))
    return o
def words(o=None): return " | ".join(s for s, _ in (o or ui())).replace(D["pw"], "***").replace(D["id"], "<id>")
def tap(x, y): adb("shell", "input", "tap", str(x), str(y)); time.sleep(1.5)
def press(rx, last=False):
    q = [b for s, b in ui() if re.search(rx, s)]
    if not q: unknown("no '%s' to press" % rx)
    b = q[-1 if last else 0]; tap((b[0] + b[2]) // 2, (b[1] + b[3]) // 2); return True
def unknown(what):
    # not guessed: the picture and everything the phone tells about its windows are kept for the next version of this test, and the lines of this step are NOT RUN
    U[0] += 1; n = "%02d" % U[0]; shot("not-recognised-" + n); os.makedirs("out/unknown", exist_ok=True); d = ui(); w = words(d).replace("\n", " ")
    t = ["%s %s" % (time.strftime("%H:%M:%S"), what), "", "texts and where they are:"] + ["%s %r" % (b, s) for s, b in d] + ["", "the whole list:", adb("exec-out", "cat", "/sdcard/u.xml") if LIST[0] else "the phone could not write it", "", "windows:", adb("shell", "dumpsys window windows | grep -E 'Window #|mCurrentFocus|mFocusedApp'"), "", "what the app wrote about its storage:", adb("logcat", "-d", "-v", "time", "-s", "SavedSecrets")]
    open("out/unknown/%s.txt" % n, "w", encoding="utf8").write("\n".join(t).replace(D["pw"], "***").replace(html.escape(D["pw"]), "***").replace(re.sub(r"(\d{3})(?=\d)", r"\1 ", D["id"]), "<id>")); raise CannotJudge("not recognised: %s. Picture not-recognised-%s, all texts in unknown/%s.txt. There is: %s" % (what, n, n, w[:200] or "no text"))
def typ(s): adb("shell", "input", "text", s); time.sleep(1.5)
def key(n): adb("shell", "input", "keyevent", str(n)); time.sleep(2)
def code():
    h = hmac.new(base64.b32decode(D["totp"]), struct.pack(">Q", int(time.time()) // 30), hashlib.sha1).digest(); o = h[19] & 15; return "%06d" % ((struct.unpack(">I", h[o:o + 4])[0] & 0x7fffffff) % 10 ** 6)
BUSY = r"Connecting|Logging in|Please wait|(^|\| )(OK|Cancel|Retry|Close|Dismiss)( \||$)"
def colours(p):
    # how many clearly different colours there are in areas, not at edges
    p = p.convert("RGB").resize((216, 480), Image.BOX).crop((0, 20, 216, 460)); edge = Image.new("L", p.size)
    for x, y in ((1, 0), (0, 1), (-1, 0), (0, -1)):
        for d in ImageChops.difference(p, ImageChops.offset(p, x, y)).split(): edge = ImageChops.lighter(edge, d)
    q = p.point(lambda v: v & 240); q.paste((1, 1, 1), mask=edge.point(lambda v: 255 * (v > 6))); return sum(1 for n, c in q.getcolors(99999) if n >= 4 and c != (1, 1, 1))
def red_text():
    # the reason stands in red in the window of the password and of the code. Without one there were 0 such points, with the shortest one more than 400
    r, g, b = picture().resize((432, 960)).split(); m = Image.new("L", r.size, 255)
    for x in (r.point(lambda v: 255 * (v > 130)), g.point(lambda v: 255 * (v < 70)), b.point(lambda v: 255 * (v < 90)), ImageChops.subtract(r, g).point(lambda v: 255 * (v > 90))): m = ImageChops.darker(m, x)
    return m.histogram()[255]
def look():
    # what the phone shows: the question of its own lock, the window for the password or the code, or the picture of the other computer
    s = words(); f = adb("shell", "dumpsys window | grep -E 'mCurrentFocus|Window #.*(BiometricPrompt|ConfirmDeviceCredential|ConfirmLock)'")
    if re.search("BiometricPrompt|ConfirmDeviceCredential|ConfirmLock", f) or "Open the saved passwords" in s or re.search(r"Enter (your )?PIN|Use PIN", s): return "lock", s
    if "Remember password" in s: return "password", s
    if "Do you want to enter again" in s: return "wrong", s
    if "Trust this device" in s or "Verification code" in s: return "code", s
    if LIST[0] and P in f and not re.search(BUSY, s) and colours(picture()) > 150: return "picture", s
    return None, s  # without a list a window over the picture would not be seen: up to 282 colours were left then
def where(limit=60, not_=()):
    # not_: what was there before and may stay for a moment. If it stays until the end, that is an answer too ("still ..."). A window this test does not know is no answer
    t = time.time(); a = s = ""
    while time.time() - t < limit:
        a, s = look()
        if a and a not in not_: print("%s the phone shows: %s | %s" % (time.strftime("%H:%M:%S"), a, s.replace("\n", " ")[:300]), flush=True); return a
        time.sleep(1)
    if a: print("%s still there after %d seconds: %s" % (time.strftime("%H:%M:%S"), limit, a), flush=True); return "still " + a
    unknown("the window after %d seconds" % limit)
def link(): adb("shell", "am start -a android.intent.action.VIEW -d 'remotedesk://connect/%s'" % D["id"])
def fresh(): adb("shell", "am", "force-stop", P); time.sleep(2); adb("logcat", "-c")
def lock_open():
    for _ in range(2):
        time.sleep(2); typ(PIN); key(66)
        if look()[0] != "lock": return
def lock_cancel():
    # the first "back" may only put the keyboard away
    for _ in range(3):
        key(4)
        if look()[0] != "lock": return
def said(): return [(a, int(b)) for a, b in re.findall(r"SavedSecrets.*?: (\w+), lost (-?\d+)", adb("logcat", "-d", "-v", "brief", "-s", "SavedSecrets"))]  # what the app wrote about its storage: the answer and how many were lost
def why(*states):
    # the window says why: the red text is there, and the app itself wrote the reason that belongs to it
    n = red_text(); l = (said() or [("nothing", 0)])[-1]; return n >= 150 and l[0] in states, "red text: %d points, the app wrote: %s, lost %d" % (n, *l), l[1]
def give_password(remember):
    typ(D["pw"]); ok = not remember or press("Remember password"); return press("^OK$", True) and ok
def give_code(trust=False):
    typ(code()); ok = not trust or press("Trust this device"); return press("^OK$", True) and ok  # the code first: the field has the cursor, and its name is not on the list
def kept():
    # the form in which each secret lies on the disk: nothing, sealed with the key of the phone's lock ("sealed"), or the former way ("former")
    o = {}; form = lambda b: "nothing" if not b else "sealed" if b.startswith(b"ks1:") else "former" if b.startswith(b"00") else "OPEN TEXT" if D["pw"].encode() in b else "other"
    for f in adb("shell", "find %s -path '*peers*' -name '*.toml'" % HOME).split():
        for n in range(3):
            # read as the program reads it: the entry of the trusted phone has quotes within quotes
            try: c = tomllib.loads(adb("exec-out", "cat", f)); d = c.get("trusted_device_v2"); d = bytes(json.loads(d)["ciphertext"]) if d else None; break
            except (ValueError, KeyError, TypeError) as e:
                if n == 2: raise CannotJudge("the file of this computer on the phone could not be read: %s: %s" % (type(e).__name__, e))
                time.sleep(2)
        o["password"] = form(bytes(c.get("password", [])))
        if d is not None: o["trusted device"] = form(d)
    o["key file"] = "there" if "saved_secrets.key" in adb("shell", "ls %s/no_backup" % HOME) else "none"
    o["open text anywhere"] = [x.replace(HOME, "") for x in adb("shell", "grep -rlF '%s' %s" % (D["pw"], HOME)).split() if x.startswith(HOME)]; return o
def apk(d): return [os.path.join(d, f) for f in os.listdir(d) if f.endswith(".apk")][0]

def install(d): o = adb("install", "-r", "-g", apk(d), t=240); print(o); return "Success" in o
def unlocked(limit=60): a = where(limit); return (lock_open() or where(60, ("lock",))) if a == "lock" else a
def keep_now():
    # each step begins with a password that is kept. If the step before it broke off, it is typed and kept here
    if kept().get("password") == "sealed": return
    fresh(); link(); a = unlocked(90)
    if a == "password": give_password(True); a = where(60, ("password",)); a = (lock_open() or where(60, ("lock", "password"))) if a == "lock" else a
    if a == "code": give_code(True); a = where(60, ("code",)); a = (lock_open() or where(60, ("lock", "code"))) if a == "lock" else a
    time.sleep(5); k = kept(); print("kept once more for this step:", a, k, flush=True)
    if a != "picture" or k.get("password") != "sealed": raise CannotJudge("no password is kept at the beginning of this step, and none could be kept now: %s, %s" % (a, k))
def session():
    if look()[0] == "picture": return
    fresh(); link(); a = unlocked(90)
    if a != "picture": raise CannotJudge("there is no connection at the beginning of this step: " + a)

def start():
    print(adb("root")); time.sleep(4); adb("wait-for-device"); time.sleep(2); adb("shell", "settings put secure immersive_mode_confirmations confirmed; settings put system screen_off_timeout 1800000; svc power stayon true")
def old_version():
    # the version of the store saves the password in its own way. This is the control: the test can see the former form
    ok = install("old"); fresh(); link(); a = where(90); shot("old-password"); ok = ok and a == "password" and give_password(True); b = where(60, ("password",)); ok = ok and b == "code" and give_code(); c = where(60, ("code",)); shot("old-in"); time.sleep(3); k = kept(); fresh()
    result("control: the version of the store saved the password in the former way", ok and c == "picture" and k.get("password") == "former", "%s, %s, %s; %s" % (a, b, c, k)); return k.get("password") == "former"
def new_version():
    ok = install("built"); result("control: the new version is installed over the old one", ok); return ok
def screen_lock():
    o = adb("shell", "locksettings set-pin " + PIN); v = adb("shell", "locksettings verify --old " + PIN); ok = "Pin set to" in o and "didn't match" not in v; result("control: the phone has a screen lock", ok, o + " | " + v); return ok
def moved():
    # a screen lock, the new version over the old one: the saved password moves, nobody types it again
    fresh(); link(); a = where(90); shot("new-lock"); lock_open(); b = where(60, ("lock",)); shot("new-code"); ok = b == "code" and give_code(True); c = where(60, ("code",)); shot("new-in"); time.sleep(5); k = kept()
    result("new version over the old one: the phone asks for its lock, the saved password works without typing it", a == "lock" and ok and c == "picture", "%s, %s, %s; %s" % (a, b, c, said()))
    result("the password moved: sealed on the disk, nothing in the former way, no open text", k.get("password") == "sealed" and k["key file"] == "there" and not k["open text anywhere"], k); result("the phone is trusted, and that is sealed too", k.get("trusted device") == "sealed", k)
def second_time():
    # as a person does it: open the app, touch the computer, open the lock
    keep_now()
    fresh(); adb("shell", "monkey", "-p", P, "-c", "android.intent.category.LAUNCHER", "1"); time.sleep(20); shot("home"); card = r"\s?".join(D["id"]); q = [b for s, b in ui() if re.search(card, s) and b[1] > 520]; t = time.time()  # further up stands the field with the last number
    if not q: unknown("no card of this computer in the list")
    tap((q[-1][0] + q[-1][2]) // 2, (q[-1][1] + q[-1][3]) // 2)
    a = where(40); s1 = time.time() - t; lock_open() if a == "lock" else None; t = time.time(); b = where(60, ("lock",)); s2 = time.time() - t; shot("second-time")
    result("the second time: the app, one touch on the computer, the phone's lock, and the picture is there. No password and no code", a == "lock" and b == "picture", "%s, %s. Seconds until the lock question %.0f, from the lock to the picture %.0f (the test looks about every 3 seconds)" % (a, b, s1, s2))
def away(answer_):
    # the connection breaks off while the app is away for longer than 5 minutes: before it connects again the phone asks for its lock.
    # The last picture stays on the screen for a moment, so "picture" counts only after the lock was seen, and has to be there twice
    key(3); time.sleep(310); adb("shell", "svc wifi disable; svc data disable"); time.sleep(40); adb("shell", "svc wifi enable; svc data enable"); time.sleep(15); adb("logcat", "-c"); adb("shell", "monkey", "-p", P, "-c", "android.intent.category.LAUNCHER", "1")
    a = where(150, ("picture",)); shot("away-back"); answer_() if a == "lock" else None; b = where(90, ("lock",)); w = why("cancelled"); time.sleep(10); c = where(30, ("lock",)); shot("away-after"); return a, b, c, w
def away_confirmed():
    keep_now(); session()
    a, b, c, w = away(lock_open); result("away for more than 5 minutes and the connection broke off: the phone's lock is asked first, then the picture is there without a password or a code", (a, b, c) == ("lock", "picture", "picture"), "%s, %s, %s; %s" % (a, b, c, said()))
def away_cancelled():
    keep_now(); session()
    a, b, c, w = away(lock_cancel); result("the same, but not confirmed: the window that asks says why it asks", a == "lock" and b in ("code", "password") and w[0], "%s, %s; %s" % (a, b, w[1]))
def cancelled():
    keep_now()
    fresh(); link(); a = where(60); lock_cancel() if a == "lock" else None; b = where(40, ("lock",)); w = why("cancelled"); shot("cancelled"); k = kept(); result("not confirmed: the app says so, asks for the password and nothing is lost", a == "lock" and b == "password" and w[0] and k.get("password") == "sealed", "%s, %s, %s, %s" % (a, b, w[1], k))
def copied():
    # everything of the app copied, also its protected folder, and put into an app that never had the key: like another phone
    keep_now()
    fresh(); print(adb("shell", "tar -C /data/data -cf /data/local/tmp/copy.tar " + P)); own = adb("shell", "stat -c %U " + HOME).strip(); print(adb("shell", "pm clear " + P)); print(adb("shell", "tar -C /data/data -xf /data/local/tmp/copy.tar && chown -R %s:%s %s && restorecon -DR %s" % (own, own, HOME, HOME)))
    k = kept(); full = k.get("password") == "sealed" and k["key file"] == "there"; result("control: the copy is complete", full, k)
    if not full: return False
    adb("shell", "pm grant %s android.permission.POST_NOTIFICATIONS" % P); link(); b = unlocked(90); w = why("open"); shot("copied"); k = kept()
    result("a copy of the data does not open the computer: the password is asked again and the app says why", b == "password" and w[0] and w[2] > 0 and k.get("password") == "nothing", "%s, %s, %s" % (b, w[1], k))
    ok = b == "password" and give_password(True); c = where(60, ("password",)); give_code() if c == "code" else None; c = where(60, ("code",)); time.sleep(3); k = kept(); shot("kept-again"); result("typed once more and kept again, with a new key", ok and c == "picture" and k.get("password") == "sealed", "%s, %s" % (c, k))
def no_lock():
    o = adb("shell", "locksettings clear --old " + PIN); print(o)
    if "didn't match" in o: raise CannotJudge("the screen lock of the phone could not be removed: " + o)
def lock_removed():
    keep_now()
    fresh(); no_lock(); link(); a = where(90); w = why("no_screen_lock"); shot("lock-removed"); k = kept(); result("the screen lock was removed: what was saved is removed too, and the app says why", a == "password" and w[0] and w[2] > 0 and k.get("password") == "nothing" and k.get("trusted device") in (None, "nothing"), "%s, %s, %s" % (a, w[1], k))
def without_lock():
    # nothing is kept without a screen lock, and connecting is still possible
    no_lock(); fresh(); link(); a = where(90); ok = a == "password" and give_password(True); time.sleep(4); a = where(20); w = why("no_screen_lock"); shot("no-lock"); press("^OK$", True) if a == "password" else None; b = where(60, ("password",)); give_code() if b == "code" else None; b = where(60, ("code",)); time.sleep(3); k = kept(); shot("no-lock-in")
    result("no screen lock: the password is not kept, the app says why, and it connects without keeping it", ok and a == "password" and w[0] and b == "picture" and k.get("password") == "nothing" and not k["open text anywhere"], "%s, %s, %s, %s" % (a, w[1], b, k))

begin("phone_keep.py"); step("the phone is ready", start); step("old version", old_version); step("new version", new_version); step("screen lock", screen_lock); step("moved", moved, after=["old version", "new version", "screen lock"])
for name, f in (("second time", second_time), ("away", away_confirmed), ("away, not confirmed", away_cancelled), ("not confirmed", cancelled), ("copy", copied), ("lock removed", lock_removed)): step(name, f, after=["new version", "screen lock"])
step("no lock", without_lock, after=["new version"])
finish("phone_keep.py")
