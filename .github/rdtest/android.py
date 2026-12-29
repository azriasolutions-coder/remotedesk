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
link(); time.sleep(30); shot("session"); o = dump("session"); result("session screen", None, [s for s, _, _ in o if s][:20])
w, h = 1080, 2400
for name, (x, y) in {"tap-centre": (540, 1000), "tap-upper": (540, 700), "tap-high": (540, 450)}.items(): tap(x, y); time.sleep(2); shot(name)
dump("after-taps"); adb("shell", "input", "swipe", "540", "900", "540", "1300", "400"); time.sleep(2); shot("swipe"); tap(540, 1000); shot("tap-after-swipe")
adb("shell", "input", "text", "phone123"); time.sleep(3); shot("typed")
adb("shell", "input", "keyevent", "4"); time.sleep(3); shot("back"); dump("back")
print(adb("shell", "logcat -d -t 4000 | grep -iE 'relay|punch|establish|FATAL|flutter' | tail -40").replace(D["id"], "<id>").replace(D["pw"], "***"))
print("failed checks:", FAILED)
