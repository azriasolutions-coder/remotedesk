"""expect.py <log of cargo test> <how many tests> [pattern of the tests that must fail]
Every test that the pattern names must fail, every other one must pass, and none may be missing."""
import re, sys
log, count, bad = open(sys.argv[1], encoding="utf8", errors="replace").read(), int(sys.argv[2]), sys.argv[3] if len(sys.argv) > 3 else None
got = dict(re.findall(r"^test (\S+)(?: - should panic)? \.\.\. (ok|FAILED|ignored)", log, re.M)); wrong = 0
for name, r in sorted(got.items()):
    want = "FAILED" if bad and re.search(bad, name) else "ok"; wrong += r != want
    print("%-7s %-7s wanted %-6s %s" % ("as said" if r == want else "WRONG", r, want, name))
fails = sum(r == "FAILED" for r in got.values())
print("%d tests, wanted %d. %d failed. %d not as said" % (len(got), count, fails, wrong))
sys.exit(0 if len(got) == count and not wrong and bool(bad) == bool(fails) else 1)
