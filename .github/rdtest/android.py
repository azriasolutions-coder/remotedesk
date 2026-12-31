# TEST ONLY. The phone: our signed app in an Android emulator, connecting to the installed Windows computer.
import html, os, re, subprocess, sys, time
from common import *
D = unseal("android"); N = [0]; os.makedirs("out/screens", exist_ok=True)
def adb(*a, t=60): return sh(["adb", *a], t)[1]
def shot(name):
    N[0] += 1; r = subprocess.run(["adb", "exec-out", "screencap", "-p"], capture_output=True, timeout=60).stdout
    from PIL import Image; import io
    try: Image.open(io.BytesIO(r)).convert("RGB").resize((432, 960)).save("out/screens/a%02d-%s.jpg" % (N[0], name), quality=70)
    except Exception as e: print("shot", e)
def ui():
    adb("shell", "uiautomator dump /sdcard/u.xml"); d = adb("exec-out", "cat", "/sdcard/u.xml"); o = []
    for m in re.finditer(r"<node[^>]*?>", d):
        t = re.search(r'text="([^"]*)"', m[0]); c = re.search(r'content-desc="([^"]*)"', m[0]); b = re.search(r'bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', m[0])
        s = html.unescape((t and t[1]) or (c and c[1]) or ""); 
        if b: o.append((s, tuple(map(int, b.groups())), 'clickable="true"' in m[0]))
    return o
def dump(name):
    o = ui(); open("out/ui-%s.txt" % name, "w").write("\n".join("%r %s %s" % x for x in o).replace(D["pw"], "***").replace(D["id"], "<id>")); return o
def tap(x, y): adb("shell", "input", "tap", str(x), str(y)); time.sleep(1.5)
def tap_text(rx):
    for s, b, _ in ui():
        if re.search(rx, s): tap((b[0] + b[2]) // 2, (b[1] + b[3]) // 2); return True
    return False
def link(kind="connect", q=""): adb("shell", "am start -a android.intent.action.VIEW -d 'remotedesk://%s/%s?password=%s%s'" % (kind, D["id"], D["pw"], q))
P = "com.azriasolutions.remotedesk"
print(adb("install", "-g", "apk/" + [f for f in os.listdir("apk") if f.endswith(".apk")][0], t=240))
result("app installed", "package:" in adb("shell", "pm", "path", P), adb("shell", "dumpsys package %s | grep -E 'versionCode|primaryCpuAbi'" % P))
adb("shell", "monkey", "-p", P, "-c", "android.intent.category.LAUNCHER", "1"); time.sleep(45); shot("start"); o = dump("start"); result("app opens", any(s for s, _, _ in o), [s for s, _, _ in o if s][:12])

T = "com.android.localtransport/.LocalTransport"; b = adb("shell", "bmgr enable true; bmgr transport %s; bmgr backupnow %s" % (T, P), t=120); fl = adb("shell", "dumpsys package %s | grep -m1 pkgFlags" % P)
new = os.environ.get("APK_FIXED") == "1"; took = "ALLOW_BACKUP" in fl
result("nothing of the app goes into the phone's backup" if new else "store version: the phone's backup takes the app's files (information)", (not took and "not allowed" in b) if new else None, "flags: %s, backup: %s" % (fl.strip(), b[-160:]))
def sel(name):
    o = dump(name); shot(name); return o
def find(rx, o=None):
    return next(((b[0] + b[2]) // 2, (b[1] + b[3]) // 2) for s, b, _ in (o or ui()) if re.search(rx, s)) if any(re.search(rx, s) for s, _, _ in (o or ui())) else None
def long(x, y): adb("shell", "input", "swipe", str(x), str(y), str(x), str(y), "900"); time.sleep(2)
def swipe(a, b, c, d, ms=500): adb("shell", "input", "swipe", *map(str, (a, b, c, d, ms))); time.sleep(1.5)
BAR = {"close": (64, 2336), "keyboard": (314, 2336), "mouse": (440, 2336), "more": (692, 2336)}
adb("shell", "settings", "put", "secure", "immersive_mode_confirmations", "confirmed")
CLOSE_PANEL = (972, 1520)
# Real touches through the touchscreen driver. "adb input" always reports a finger of size 1, and the app doubles exactly those
# (AccessibilityListener, for accessibility services), so one injected finger counts as two. A real finger is smaller than 1.
print(adb("root")); time.sleep(4); adb("wait-for-device"); time.sleep(2)
G = adb("shell", "getevent", "-p"); T = None
for d in re.split(r"(?m)^add device ", G):
    m = re.search(r"(/dev/input/event\d+)", d); a = dict((int(k, 16), int(v)) for k, v in re.findall(r"(?m)^\s*(?:ABS \(0003\):\s*)?([0-9a-f]{4})\s*: value -?\d+, min -?\d+, max (\d+)", d))
    if m and 0x35 in a and 0x36 in a and (T is None or 'multi_touch_1"' in d): T = (m[1], a)
print("touchscreen:", T); TID = [100]
def ev(t, c, v): return "sendevent %s %d %d %d" % (T[0], t, c, v)
def at(x, y): return [ev(3, 0x35, x * T[1][0x35] // 1080), ev(3, 0x36, y * T[1][0x36] // 2400)]
def down(x, y):
    TID[0] += 1; o = [ev(3, 0x2f, 0), ev(3, 0x39, TID[0])] + at(x, y)
    if 0x30 in T[1]: o.append(ev(3, 0x30, max(1, T[1][0x30] // 30)))
    if 0x3a in T[1]: o.append(ev(3, 0x3a, max(1, T[1][0x3a] // 2)))
    return o + [ev(1, 330, 1), ev(0, 0, 0)]
UP = lambda: [ev(3, 0x39, 4294967295), ev(1, 330, 0), ev(0, 0, 0)]
def touch(cmds): adb("shell", "; ".join(cmds)); time.sleep(1.5)
def tap(x, y): touch(down(x, y) + ["sleep 0.06"] + UP())
def long(x, y): touch(down(x, y) + ["sleep 1"] + UP()); time.sleep(1)
def finger(x1, y1, x2, y2, n=15):
    c = down(x1, y1)
    for k in range(1, n + 1): c += at(x1 + (x2 - x1) * k // n, y1 + (y2 - y1) * k // n) + [ev(0, 0, 0)]
    touch(c + UP())
def flog(name):
    s = "\n".join(l for l in adb("logcat", "-d", "-v", "time", "-s", "flutter").splitlines() if re.search(r"Finger|onPointDown|Scale", l, re.I)); print("log after %s:\n%s" % (name, s)); adb("logcat", "-c"); return s
def panel(rx, name):
    tap(*BAR["mouse"]); time.sleep(2); o = sel(name); p = find(rx, o)
    if p: tap(*p); time.sleep(2)
    q = [b for s, b, c in dump(name + "-2") if c and not s and b[0] > 850 and 1300 < b[1] < 1700]
    tap(*(((q[0][0] + q[0][2]) // 2, (q[0][1] + q[0][3]) // 2) if q else CLOSE_PANEL)); time.sleep(2); shot(name + "-closed")
# 1. mouse mode: the finger moves the pointer, a tap clicks where the pointer is
link(); time.sleep(30); shot("session"); adb("logcat", "-c")
finger(300, 1100, 520, 1180); shot("mouse-finger"); s = flog("a finger move"); result("one finger counts as one", s.count("onPointDown") == 1 and "oneFingerPan" in s and "twoFinger" not in s, "")
tap(540, 1100); time.sleep(2); shot("mouse-tap"); flog("a tap")
# 2. touch mode: a tap clicks where the finger is
panel(r"(?i)touch mode", "touch-panel"); tap(540, 1060); time.sleep(1); tap(300, 1450); time.sleep(2); shot("touch-taps"); flog("touch taps")
tap(*BAR["keyboard"]); time.sleep(5); sel("keyboard"); tap(647, 1868); tap(807, 1717); time.sleep(2); shot("typed-hi")
# a word at the speed of a quick typist: real touches on the phone keyboard, a few letters a second
def key(c): return (54 + 108 * "qwertyuiop".index(c), 1717) if c in "qwertyuiop" else (108 + 108 * "asdfghjkl".index(c), 1868)
t = time.time(); touch([x for c in "typefastorder" for x in down(*key(c)) + ["sleep 0.04"] + UP() + ["sleep 0.06"]]); print("13 letters in %.1f seconds" % (time.time() - t - 1.5)); time.sleep(2); shot("typed-quick")
# and what no hand can do: eight letters at once, sent by a program
adb("shell", "input", "text", "phone123"); time.sleep(3); shot("typed")
# a word swiped with the finger over the phone's own keyboard. What that keyboard makes of it is its choice, so this one is information
def glide(w):
    q = [key(c) for c in w]; c = down(*q[0])
    for (x1, y1), (x2, y2) in zip(q, q[1:]):
        for k in range(1, 9): c += at(x1 + (x2 - x1) * k // 8, y1 + (y2 - y1) * k // 8) + [ev(0, 0, 0)]
    touch(c + UP())
adb("shell", "input", "keyevent", "66"); time.sleep(2); glide("hello"); time.sleep(3); shot("swiped"); adb("shell", "input", "keyevent", "66"); time.sleep(2)
adb("shell", "am", "force-stop", P); time.sleep(3)
# 3. files: phone to computer and back
import hashlib
data = os.urandom(1_000_000); name = "rd-send-%s.bin" % hashlib.sha256(data).hexdigest()[:16]; open(name, "wb").write(data)
home = "/sdcard/Android/data/%s/files" % P
adb("push", name, home + "/" + name); u = adb("shell", "stat -c %%U /data/data/%s" % P).split()[-1]; adb("shell", "chown %s %s/%s" % (u, home, name))
SWAP, PASTE = (724, 2252), (852, 2252)
link("file-transfer"); time.sleep(30); o = sel("files"); q = find("rd-send", o); result("phone file screen lists the test file", bool(q), [s for s, _, _ in o if s][:14])
if q: long(*q); tap(*SWAP); time.sleep(3); sel("files-remote"); tap(*PASTE); time.sleep(15); sel("files-sent")
q = None
for k in range(9):
    q = find("rd-recv", ui())
    if q: break
    swipe(500, 1900, 500, 700, 700)
sel("files-recv"); print("remote file found:", q)
if q: long(*q); tap(*SWAP); time.sleep(3); tap(*PASTE); time.sleep(15); sel("files-received")
o = adb("shell", "sha256sum %s/rd-recv-*" % home).split(); result("file fetched to the phone is identical", len(o) == 2 and o[0][:16] in o[1], o)
# 4. Hebrew phone: same app, Hebrew interface and keyboard
adb("shell", "am", "force-stop", P); adb("shell", "setprop persist.sys.locale he-IL"); adb("shell", "stop; start"); time.sleep(20)
sh(["bash", "-c", "timeout 200 adb wait-for-device shell 'while [ \"$(getprop sys.boot_completed)\" != 1 ] || ! dumpsys window | grep -q mCurrentFocus; do sleep 2; done'"], 220); time.sleep(25)
adb("shell", "monkey", "-p", P, "-c", "android.intent.category.LAUNCHER", "1"); time.sleep(40); o = sel("he-start"); result("app opens in Hebrew", any(re.search("[א-ת]", s) for s, _, _ in o), [s for s, _, _ in o if s][:10])
link(); time.sleep(30)
# after the system restart the driver touches no longer arrive, and one tap on a button or on the phone keyboard works with "adb input" too. The remote text box still has the focus from step 2
def tap(x, y): adb("shell", "input", "tap", str(x), str(y)); time.sleep(1.5)
tap(*BAR["keyboard"]); time.sleep(6); sel("he-keyboard")
# control: English text and the "." key of the same Hebrew keyboard. If these arrive and the letters do not, the letters are the problem
[(adb("shell", "input", "text", c), time.sleep(.5)) for c in "ctl"]; time.sleep(2); tap(859, 2179); time.sleep(2); shot("he-control")
SHALOM = ((58, 1878), (807, 1878), (700, 1720), (913, 1722))
for x, y in SHALOM: tap(x, y)
time.sleep(3); shot("he-typed")
t = time.time(); adb("shell", "; ".join("input tap %d %d" % p for p in SHALOM)); print("4 Hebrew letters in %.1f seconds" % (time.time() - t)); time.sleep(3); shot("he-typed-again")
# 5. whole words. A swiped word or a chosen suggestion is handed to the app in one piece, sometimes in place of letters that were typed before.
# The test keyboard does exactly these two calls (word-keyboard/Words.java), so what was handed over is known to the letter
import base64
adb("logcat", "-c"); t = time.time(); print(adb("install", "-g", "words/words.apk")); adb("shell", "am", "force-stop", P); IME = "test.wordkeyboard/.Words"
# 30.12: "Unknown input method". My guess is that it was switched on before Android had listed it. The times below show whether that is so:
# listed after some seconds = the guess was right. Listed at once, or never = it was wrong, and the lines after it say what Android thinks of it
seen = []
for _ in range(45):
    ok = IME in adb("shell", "ime list -a -s").split(); seen.append((round(time.time() - t, 1), ok))
    if ok: break
    time.sleep(2)
print("listed after the install, seconds and yes or no:", seen[:3], "...", seen[-1]); result("test keyboard: listed by Android (information, was my guess about 30.12 right)", None, "asked %d times, first answer %s, last %s" % (len(seen), seen[0], seen[-1]))
if not seen[-1][1]:
    print(adb("shell", "pm path test.wordkeyboard; dumpsys package test.wordkeyboard | grep -iE 'InputMethod|Service|permission|stopped|enabled' | head -40")); print(adb("logcat", "-d", "-v", "time", "-s", "InputMethodManagerService:*", "InputMethodInfo:*", "PackageManager:*")[-4000:])
print(adb("shell", "ime enable %s; ime set %s" % (IME, IME))); time.sleep(3); now = adb("shell", "settings get secure default_input_method").strip(); KEYS = now == IME
result("control: the test keyboard is the keyboard of the phone", KEYS, now); adb("logcat", "-c")
link(); time.sleep(30); tap(*BAR["keyboard"]); time.sleep(6); sel("words-keyboard"); sent = 0
def line(*steps):
    global sent
    for how, text in steps + (("commit", "\n"),): adb("shell", "am broadcast -a test.wordkeyboard.TYPE --es how %s --es text %s" % (how, base64.b64encode(text.encode()).decode())); sent += 1; time.sleep(1)
line()
line(("commit", "keyboard")); line(("commit", "מקלדת")); line(("commit", "שלום"), ("commit", " עולם"))
line(("compose", "tha"), ("commit", "thanks ")); line(("compose", "תוד"), ("commit", "תודה "))
line(("compose", "helo"), ("commit", "hello ")); line(("compose", "שלמו"), ("commit", "שלום"))
time.sleep(3); shot("words-typed"); l = [x.split("wordkeyboard", 1)[-1] for x in adb("logcat", "-d", "-s", "wordkeyboard").splitlines()]
# the log breaks a message with a line break in it into two lines, only the second one ends with the answer (31.12: 8 of 20 were not counted)
n = len([x for x in l if x.rstrip().endswith("] true")]); result("control: the app took every word from the test keyboard", n == sent, "%d handed over, %d taken" % (sent, n))
print("failed checks:", FAILED)
