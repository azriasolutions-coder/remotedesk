# TEST ONLY. The other computer: tries each way in, with the right password, and reads what the program answers.
import sys, urllib.request
PHASE = sys.argv.pop(1)
from win_lib import *
NEW = WHO == "safe"; OPEN = PHASE == "on" or not NEW
def words(): probe(); return " | ".join(t for t in texts() if len(t) < 200).replace(D["id"], "<id>").replace(D["pw"], "***")
def way(name, refusal, works, s):
    # open: it really worked. closed: the program said why. Anything else (offline, wrong password, nothing) fails both
    no = refusal in s
    result("%s: %s %s" % (PHASE, name, "works" if OPEN else "is refused"), (works and not no) if OPEN else (no and not works), "worked: %s, refusal shown: %s, window: %s" % (works, no, s[-300:]))
def terminal():
    start("--terminal", D["id"], "--password", D["pw"], wait=25); shot(PHASE + "-terminal"); s = words()
    if "No permission" not in s:
        centre(); time.sleep(1); typ("mkdir C:\\Users\\Public\\term%s" % PHASE[:2]); keyboard.send_keys("{ENTER}"); time.sleep(4); shot(PHASE + "-terminal-typed"); s = words()
    # what a terminal shows cannot be read from here. Open = no message at all. That the command really ran is checked on the other side
    way("remote terminal", "No permission of terminal", not re.search("Alert|Error|assword|offline|failed", s), s)
def terminal_no_password():
    # RD-1: only the ID is known. A Windows name and a wrong Windows password are tried, the RemoteDesk password is not given
    start("--terminal-admin", D["id"], "--request-approval", wait=20); shot(PHASE + "-guess-0"); s = words(); print("dialog:", s[-500:])
    typ("runneradmin"); keyboard.send_keys("{TAB}"); typ("Guess1234x"); time.sleep(1); shot(PHASE + "-guess-1"); click_on("OK") or keyboard.send_keys("{ENTER}"); time.sleep(12); shot(PHASE + "-guess-2"); s = words()
    way("guessing a Windows password with only the ID", "No permission of terminal", "Incorrect username or password" in s, s)
def tunnel():
    kill(); p = os.environ["APPDATA"] + "/RemoteDesk/config/peers"; os.makedirs(p, exist_ok=True)
    # the list of tunnels is kept in the file of this computer, written by the normal session before
    f = "%s/%s.toml" % (p, D["id"]); old = open(f, encoding="utf8").read(); got = ""
    open(f, "w", encoding="utf8").write('port_forwards = [[15555, "localhost", 8099]]\n' + re.sub(r"(?m)^port_forwards\s*=.*\n", "", old))
    start("--port-forward", D["id"], "--password", D["pw"], wait=20)
    for _ in range(3):
        try: got = urllib.request.urlopen("http://127.0.0.1:15555/", timeout=25).read().decode("ascii", "replace"); break
        except Exception as e: print("tunnel:", repr(e)[:200]); time.sleep(2)
    shot(PHASE + "-tunnel"); s = words(); way("TCP tunnel to a service inside the computer", "No permission of IP tunneling", got == D["nonce"], s); kill()
    open(f, "w", encoding="utf8").write(old)
def camera():
    # the test computers have no camera, so "open" means: the permission was given and the answer is about the camera itself
    start("--view-camera", D["id"], "--password", D["pw"], wait=25); shot(PHASE + "-camera"); s = words()
    way("camera", "No permission of viewing camera", "No cameras" in s or "No displays" in s, s)
def sweep():
    import json
    p = json.load(open("creds/spot.json")); a = first_try(D["pw"]); r = remote_rect(); shot(PHASE + "-settings-seen")
    result(PHASE + ": normal session is open for the click test", a == "accepted" and bool(p), a)
    if not p: return
    U = ctypes.windll.user32; bar = 40; off = 28 + (U.GetSystemMetrics(1) - bar - 28 - U.GetSystemMetrics(1)) // 2
    for y in list(range(690, p["top"], -24)) + [p["top"]]: mouse.move(coords=(p["x"] - 60, y + off)); time.sleep(.2); mouse.click(coords=(p["x"], y + off)); time.sleep(.35)
    shot(PHASE + "-settings-clicked")
for f in (sweep, terminal, terminal_no_password, tunnel, camera):
    try: f()
    except Exception as e: result("%s: %s could be tested" % (PHASE, f.__name__), False, repr(e)[:300])
kill(); os.makedirs("done", exist_ok=True); open("done/x", "w").write("ok"); print("failed checks:", FAILED)
