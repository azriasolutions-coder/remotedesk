"""Every way in which a connection ends, and whether the computer is locked then (RD-10).
Reads src/server/connection.rs of the folder given. A call on_close(..., false) that is not in the
list below turns it red, so a new ending cannot come in without somebody deciding about it."""
import re, sys
KEEP = {  # endings that must not lock, and why
    "privacy mode on by other": "somebody else is connected and works. Their own session locks at its end only if they ticked it too",
    "port forward": "a tunnel has no screen and cannot ask for a lock",
    "switch sides": "the other side asks for it and this computer then shows theirs. If nobody is here it stays open: the guide says not to use it then",
}
src = open(sys.argv[1] + "/src/server/connection.rs", encoding="utf8").read().replace("\r\n", "\n")
code = src[:src.index("\nmod test {")]
calls = list(re.finditer(r"\.on_close\(\s*(.+?),\s*(true|false)\s*,?\s*\)\s*\.await", code, re.S))
assert len(calls) == len(re.findall(r"\.on_close\(", code)), "a call in a form this script does not know"
bad = 0
for c in calls:
    line = code.count("\n", 0, c.start()) + 1
    before = code[:c.start()].split("\n")[-25:]
    near = "\n".join(before)
    what = c.group(1).strip()
    if "PrvOnByOther" in near and "rx_from_authed" in near: name = "privacy mode on by other"
    elif "try_port_forward_loop" in near: name = "port forward"
    elif "switch" in what.lower(): name = "switch sides"
    else: name = ""
    lock = c.group(2) == "true"
    ok = lock or name in KEEP
    bad += not ok
    print("%-4s line %-5d lock=%-5s %-52s %s" % ("ok" if ok else "BAD", line, c.group(2), what[:52], "" if lock else KEEP.get(name, "the computer may stay open")))
print("%d endings, %d that leave the computer open" % (len(calls), bad))
sys.exit(1 if bad else 0)
