# TEST ONLY. The last step of a job. Red if a line failed, if something was not run, or if a program did not reach its own last line: silence is never green
import os, sys
L = [l.rstrip("\n").split("|", 3) for l in open("out/results.txt", encoding="utf8") if l.startswith("RESULT|")] if os.path.exists("out/results.txt") else []
bad = [l for l in L if l[1] in ("FAIL", "NOT RUN")]; names = lambda tag: [l[2] for l in L if l[1] == tag]; cut = [n for n in names("BEGIN") if names("END").count(n) < names("BEGIN").count(n)]
for l in bad + [l for l in L if l[1] == "KNOWN"]: print(*l[1:], sep=" | ")
for n in dict.fromkeys(cut): print("did not reach its last line |", n)
if not names("PASS"): print("nothing was proven")
print("%d lines, %d proven, %d failed, %d not run, %d known" % (len(L), len(names("PASS")), len(names("FAIL")), len(names("NOT RUN")), len(names("KNOWN")))); sys.exit(bool(bad or cut or not names("PASS")))
