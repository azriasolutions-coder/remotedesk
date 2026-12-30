# TEST ONLY. The other computer: can it reach a computer with nobody signed in, and sign in there?
import sys; STEP = sys.argv.pop(1)
from win_lib import *
BOOT = WHO.endswith("boot")
if STEP == "a": restart_a()
elif STEP == "watch":
    # times are UTC. Israel is two hours ahead
    t, down, back, ok, bad = time.time(), None, None, 0, 0
    while time.time() - t < 60 * 315:
        a = first_try(D["pw"]); now = time.strftime("%H:%M:%S", time.gmtime()); s = [x for x in texts() if re.search("offline|Failed|error|timeout|deadline", x, re.I)][:3]; print(now, a, s, flush=True)
        if a == "accepted":
            ok += 1; bad = 0
            if down: back = now; shot("back"); break
        else:
            bad += 1; first = now if bad == 1 else first
            if bad == 2 and not down: down = first; shot("down")
        kill(); time.sleep(70)
    result("connected again and again through the relay", ok > 1, "%d good connections" % ok)
    result("relay outage seen", None, "first failure %s UTC, working again %s UTC" % (down, back)); 
    if down: result("both computers came back by themselves after the outage", back is not None, back)
elif BOOT:
    n, gone = back_after(1500, True); shot("after-restart"); result("computer went away during the restart", gone is not None, "after %ss" % gone); result("reachable again after a real restart, before anyone signed in", n is not None, "after %ss" % n)
else:
    time.sleep(90); n, _ = back_after(300, False); shot("nobody-signed-in"); result("reachable with nobody signed in", n is not None, "after %ss" % n)
    if n is not None:
        centre(); time.sleep(1); keyboard.send_keys("{SPACE}"); time.sleep(10); shot("sign-in-page")
        for k in range(2):
            typ(D["os"]); time.sleep(1); shot("sign-in-typed-%d" % k); keyboard.send_keys("{ENTER}"); time.sleep(20); shot("sign-in-after-%d" % k)
            if k == 0: keyboard.send_keys("{ENTER}"); time.sleep(8); shot("sign-in-again")
        time.sleep(15); a = first_try(D["pw"]); shot("signed-in"); result("still reachable after signing in", a == "accepted", a)
kill(); print("failed checks:", FAILED)
