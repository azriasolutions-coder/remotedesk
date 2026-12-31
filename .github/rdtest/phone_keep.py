# TEST ONLY. The phone keeps the password of a computer: sealed on the disk, opened with the screen lock of the phone, never in the former way.
# Two-factor is on at the computer. The files of the app are read as root of the emulator. Only their form is printed, never what is in them
import hashlib, hmac, base64, html, io, json, os, re, struct, subprocess, time
from common import *
from PIL import Image
D = unseal("keep"); N = [0]; P = "com.azriasolutions.remotedesk"; HOME = "/data/data/" + P; PIN = "2580"; os.makedirs("out/screens", exist_ok=True)
def adb(*a, t=90): return sh(["adb", *a], t)[1]
def picture(): return Image.open(io.BytesIO(subprocess.run(["adb", "exec-out", "screencap", "-p"], capture_output=True, timeout=60).stdout)).convert("RGB")
def shot(name):
    N[0] += 1
    try: picture().resize((432, 960)).save("out/screens/k%02d-%s.jpg" % (N[0], name), quality=70)
    except Exception as e: print("shot", e)
def ui():
    adb("shell", "uiautomator dump /sdcard/u.xml"); d = adb("exec-out", "cat", "/sdcard/u.xml"); o = []
    for m in re.finditer(r"<node[^>]*?>", d):
        s = " ".join(html.unescape(x) for x in re.findall(r' (?:text|content-desc|hint)="([^"]+)"', m[0])); b = re.search(r'bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', m[0])
        if b and s: o.append((s, tuple(map(int, b.groups()))))
    return o
def words(o=None): return " | ".join(s for s, _ in (o or ui())).replace(D["pw"], "***").replace(D["id"], "<id>")
def tap(x, y): adb("shell", "input", "tap", str(x), str(y)); time.sleep(1.5)
def press(rx, last=False):
    q = [b for s, b in ui() if re.search(rx, s)]
    if q: b = q[-1 if last else 0]; tap((b[0] + b[2]) // 2, (b[1] + b[3]) // 2)
    else: print("not on the screen:", rx, "|", words()[:300])
    return bool(q)
def typ(s): adb("shell", "input", "text", s); time.sleep(1.5)
def key(n): adb("shell", "input", "keyevent", str(n)); time.sleep(2)
def code():
    h = hmac.new(base64.b32decode(D["totp"]), struct.pack(">Q", int(time.time()) // 30), hashlib.sha1).digest(); o = h[19] & 15; return "%06d" % ((struct.unpack(">I", h[o:o + 4])[0] & 0x7fffffff) % 10 ** 6)
HOMEPAGE = r"(?s)^(Connection|Chat|Settings|Share screen)(\s|$)"
def where(limit=60, not_=()):
    # what the phone shows: the question of the phone's own lock, the window for the password or the code, or the picture of the other computer
    t = time.time(); s = ""
    while time.time() - t < limit:
        o = ui(); s = words(o); now = None
        if "Open the saved passwords" in s or re.search(r"Enter (your )?PIN|Use PIN", s) or "BiometricPrompt" in adb("shell", "dumpsys window | grep -m1 mCurrentFocus"): now = "lock"
        elif "Password Required" in s: now = "password"
        elif "Verification code" in s: now = "code"
        elif "Wrong password" in s: now = "wrong"
        elif not any(re.search(HOMEPAGE, x) for x, _ in o) and not re.search("Connecting|Logging in|Error|Please wait", s):
            p = picture().crop((0, 500, 1080, 1700)).resize((108, 120)); now = "picture" if len(set(p.getdata())) > 200 else None
        if now and now not in not_: return now
        time.sleep(1)
    print("nothing known on the screen:", s[:400]); return "unknown"
def link(): adb("shell", "am start -a android.intent.action.VIEW -d 'remotedesk://connect/%s'" % D["id"])
def fresh(): adb("shell", "am", "force-stop", P); time.sleep(2); adb("logcat", "-c")
def lock_open(): typ(PIN); key(66)
def said(): return [x.split("SavedSecrets", 1)[-1][:90] for x in adb("logcat", "-d", "-v", "brief", "-s", "SavedSecrets").splitlines() if "SavedSecrets" in x]
def give_password(remember):
    typ(D["pw"]); ok = not remember or press("Remember password"); return press("^OK$", True) and ok
def give_code(trust=False):
    ok = not trust or press("Trust this device"); (press("^Verification code") if trust else None); typ(code()); return press("^OK$", True) and ok
def kept():
    # the form in which each secret lies on the disk: nothing, sealed with the key of the phone's lock ("sealed"), or the former way ("former")
    o = {}; form = lambda b: "nothing" if not b else "sealed" if b.startswith(b"ks1:") else "former" if b.startswith(b"00") else "OPEN TEXT" if D["pw"].encode() in b else "other"
    for f in adb("shell", "find %s -path '*peers*' -name '*.toml'" % HOME).split():
        t = adb("exec-out", "cat", f); m = re.search(r"(?m)^password = \[([\d,\s]*)\]", t); b = bytes(int(x) for x in m[1].replace("\n", " ").split(",") if x.strip()) if m else b""
        o["password"] = form(b); m = re.search(r"(?m)^\"?trusted[\w-]*\"? = ['\"](.+)['\"]", t)
        if m: o["trusted device"] = form(bytes(json.loads(m[1].replace('\\"', '"')).get("ciphertext", [])))
    o["key file"] = "there" if "saved_secrets.key" in adb("shell", "ls %s/no_backup" % HOME) else "none"
    o["open text anywhere"] = [x.replace(HOME, "") for x in adb("shell", "grep -rlF '%s' %s" % (D["pw"], HOME)).split() if x.startswith(HOME)]; return o
def apk(d): return [os.path.join(d, f) for f in os.listdir(d) if f.endswith(".apk")][0]

print(adb("root")); time.sleep(4); adb("wait-for-device"); time.sleep(2); adb("shell", "settings put secure immersive_mode_confirmations confirmed; settings put system screen_off_timeout 1800000; svc power stayon true")
# 1. the version of the store saves the password in its own way. This is the control: the test can see the former form
print(adb("install", "-g", apk("old"), t=240)); fresh(); link(); a = where(90); shot("old-password"); ok = a == "password" and give_password(True); b = where(60); ok = ok and b == "code" and give_code(); c = where(60); shot("old-in"); k = kept()
result("control: the version of the store saved the password in the former way", ok and c == "picture" and k.get("password") == "former", "%s, %s, %s; %s" % (a, b, c, k)); fresh()
# 2. a screen lock, the new version over the old one: the saved password moves, nobody types it again
print(adb("shell", "locksettings set-pin " + PIN)); print(adb("install", "-r", "-g", apk("built"), t=240)); link(); a = where(90); shot("new-lock"); lock_open(); b = where(60, ("lock",)); shot("new-code"); ok = b == "code" and give_code(True); c = where(60, ("code",)); shot("new-in"); time.sleep(5); k = kept()
result("new version over the old one: the phone asks for its lock, the saved password works without typing it", a == "lock" and ok and c == "picture", "%s, %s, %s; %s" % (a, b, c, said()))
result("the password moved: sealed on the disk, nothing in the former way, no open text", k.get("password") == "sealed" and k["key file"] == "there" and not k["open text anywhere"], k); result("the phone is trusted, and that is sealed too", k.get("trusted device") == "sealed", k)
# 3. the second time, as a person does it: open the app, touch the computer, open the lock
fresh(); adb("shell", "monkey", "-p", P, "-c", "android.intent.category.LAUNCHER", "1"); time.sleep(20); shot("home"); i = D["id"]; card = r"\s?".join(i); q = [b for s, b in ui() if re.search(card, s)]; t = time.time()
if q: tap((q[-1][0] + q[-1][2]) // 2, (q[-1][1] + q[-1][3]) // 2)
a = where(40); s1 = time.time() - t; lock_open(); t = time.time(); b = where(60, ("lock",)); s2 = time.time() - t; shot("second-time")
result("the second time: the app, one touch on the computer, the phone's lock, and the picture is there. No password and no code", bool(q) and a == "lock" and b == "picture", "card seen: %s, %s, %s. Seconds until the lock question %.0f, from the lock to the picture %.0f (the test looks about every 3 seconds)" % (bool(q), a, b, s1, s2))
# 3b. the connection breaks off while the app is away for longer than 5 minutes: before it connects again the phone asks for its lock, and then no password and no code.
# The last picture stays on the screen for a moment, so "picture" counts only after the lock was seen, and has to be there twice
def away(answer_):
    key(3); time.sleep(310); adb("shell", "svc wifi disable; svc data disable"); time.sleep(40); adb("shell", "svc wifi enable; svc data enable"); time.sleep(15); adb("logcat", "-c"); adb("shell", "monkey", "-p", P, "-c", "android.intent.category.LAUNCHER", "1")
    a = where(150, ("picture",)); shot("away-back"); answer_(); b = where(90, ("lock",)); s = words(); time.sleep(10); c = where(30, ("lock",)); shot("away-after"); return a, b, c, s
a, b, c, s = away(lock_open); result("away for more than 5 minutes and the connection broke off: the phone's lock is asked first, then the picture is there without a password or a code", (a, b, c) == ("lock", "picture", "picture"), "%s, %s, %s; %s" % (a, b, c, said()))
a, b, c, s = away(lambda: key(4)); result("the same, but not confirmed: the window that asks says why it asks", a == "lock" and b in ("code", "password") and "not confirmed on the phone" in s, "%s, %s; %s" % (a, b, said()))
# 4. the lock is not opened
fresh(); link(); a = where(60); key(4); b = where(40, ("lock",)); s = words(); shot("cancelled"); k = kept(); result("not confirmed: the app says so, asks for the password and nothing is lost", a == "lock" and b == "password" and "not confirmed on the phone" in s and k.get("password") == "sealed", "%s, %s, %s" % (a, b, k))
# 5. everything of the app copied, also its protected folder, and put into an app that never had the key: like another phone
fresh(); print(adb("shell", "tar -C /data/data -cf /data/local/tmp/copy.tar " + P)); own = adb("shell", "stat -c %U " + HOME).strip(); print(adb("shell", "pm clear " + P)); print(adb("shell", "tar -C /data/data -xf /data/local/tmp/copy.tar && chown -R %s:%s %s && restorecon -DR %s" % (own, own, HOME, HOME)))
k = kept(); result("control: the copy is complete", k.get("password") == "sealed" and k["key file"] == "there", k); adb("shell", "pm grant %s android.permission.POST_NOTIFICATIONS" % P); link(); a = where(90); lock_open(); b = where(60, ("lock",)); s = words(); shot("copied"); k = kept()
result("a copy of the data does not open the computer: the password is asked again and the app says why", b == "password" and "were removed" in s and k.get("password") == "nothing", "%s, %s, %s; %s" % (a, b, k, said()))
ok = give_password(True); c = where(60, ("password",)); give_code() if c == "code" else None; c = where(60, ("code",)); k = kept(); shot("kept-again"); result("typed once more and kept again, with a new key", ok and c == "picture" and k.get("password") == "sealed", "%s, %s" % (c, k))
# 6. the screen lock of the phone is taken away
fresh(); print(adb("shell", "locksettings clear --old " + PIN)); link(); a = where(90); s = words(); shot("lock-removed"); k = kept(); result("the screen lock was removed: what was saved is removed too, and the app says why", a == "password" and "were removed" in s and "no screen lock" in s and k.get("password") == "nothing" and k.get("trusted device") in (None, "nothing"), "%s, %s; %s" % (a, k, said()))
# 7. nothing is kept without a screen lock, and connecting is still possible
give_password(True); time.sleep(4); s = words(); a = where(20); shot("no-lock"); press("^OK$", True); b = where(60, ("password",)); give_code() if b == "code" else None; b = where(60, ("code",)); k = kept(); shot("no-lock-in")
result("no screen lock: the password is not kept, the app says why, and it connects without keeping it", a == "password" and "no screen lock" in s and b == "picture" and k.get("password") == "nothing" and not k["open text anywhere"], "%s, %s, %s" % (a, b, k))
print("failed checks:", FAILED)
