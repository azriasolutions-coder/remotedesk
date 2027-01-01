# TEST ONLY. The short pair, the other computer: one question only, is each NEW connection for files or for a terminal refused from the start of the screen saver until the sign-in?
# short.py on the controlled computer counts the savers. 1: this side asks through its windows. 2: ended from here, over the connection. 3, 4 and 5: ended at the computer
from win import *
ASKED = []
def refused(kind, k):
    # one new connection, from a program started anew. True only if its window says that the computer is locked, and shows nothing of it
    t = time.time(); start("--file-transfer" if kind == "files" else "--terminal", D["id"], "--password", D["pw"], wait=5); said = False
    while not said and time.time() - t < 30: said = says()
    shown = kind == "files" and bool(rows(".", "remote") or rows("rd-", "remote")); shot("saver-%s-%d" % (kind, k))
    ASKED.append({"kind": kind, "from": round(t, 1), "to": round(time.time(), 1), "refused": said and not shown}); json.dump(ASKED, open("done/asked.json", "w")); return said and not shown
def before_files(): ok, names = comes("before"); result("before the saver: a new connection for files is let in, and a small file comes over and is identical", ok, names); return ok
def before_terminal(): ok = not terminal("before"); result("before the saver: a new terminal is not refused", ok, ""); return ok
def saver_on(wait):
    # the test window over there starts the saver 12 seconds after this key
    start(*screen(), wait=25)
    if not inside() and (time.sleep(10) or not inside()): raise CannotJudge("the computer over there is not open")
    key("F1"); kill(); time.sleep(wait)
def start_it(): saver_on(16)
def files_refused(): r = [refused("files", k) for k in (1, 2, 3)]; result("saver running: a new connection for files is refused, says why and shows nothing, three times", all(r), r)
def terminals_refused(): r = [refused("terminal", k) for k in (1, 2, 3)]; result("saver running: a new terminal is refused and says why, three times", all(r), r)
def opened(): ok = opened_again("opened"); result("the saver ended and the computer was opened with the Windows password", ok, ""); return ok
def after_files(): ok, names = comes("after"); result("signed in again: a new connection for files is let in, and the small file comes over and is identical", ok, names)
def after_terminal(): ok = not terminal("after"); result("signed in again: a new terminal is not refused", ok, "")
def ended_from_here(): saver_on(20); ok = opened_again("from-here"); result("saver 2: ended over the connection, and the computer was opened again", ok, ""); return ok
def ended_over_there(k): saver_on(42); ok = opened_again("over-there-%d" % k); result("saver %d: ended at the computer, and opened again from here" % k, ok, ""); return ok
begin("short_from.py"); BOTH = ["before: files", "before: terminal"]
step("signed on", signed_on); step("before: files", before_files, after=["signed on"]); step("before: terminal", before_terminal, after=["signed on"])
step("saver", start_it, after=BOTH); step("files", files_refused, after=["saver"]); step("terminals", terminals_refused, after=["saver"]); step("opened", opened, after=["saver"])
step("after: files", after_files, after=["opened"]); step("after: terminal", after_terminal, after=["opened"])
step("second saver", ended_from_here, after=["opened"]); step("third saver", ended_over_there, 3, after=["second saver"]); step("fourth saver", ended_over_there, 4, after=["third saver"]); step("fifth saver", ended_over_there, 5, after=["fourth saver"])
kill(); finish("short_from.py")
