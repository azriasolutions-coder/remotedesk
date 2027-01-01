"""expect_flutter.py <output of "flutter test --machine"> <how many tests> [pattern of the tests that must fail]
The same rule as expect.py: every test that the pattern names must fail, every other one must pass, and none may be missing."""
import json, re, sys
count, bad = int(sys.argv[2]), sys.argv[3] if len(sys.argv) > 3 else None; name, got, why, wrong = {}, {}, {}, 0
for l in open(sys.argv[1], encoding="utf8", errors="replace"):
    try: x = json.loads(l)
    except ValueError: continue  # what flutter itself says in between
    if not isinstance(x, dict): continue
    if x.get("type") == "testStart": name[x["test"]["id"]] = x["test"]["name"]
    elif x.get("type") == "error": why.setdefault(x["testID"], str(x["error"]).strip().replace("\n", " ; ")[:300])
    elif x.get("type") == "testDone" and not (x.get("hidden") and x["result"] == "success"): got[x["testID"]] = "skipped" if x.get("skipped") else "ok" if x["result"] == "success" else "FAILED"
for i, r in sorted(got.items(), key=lambda x: name.get(x[0], "")):
    n = name.get(i, "?"); want = "FAILED" if bad and re.search(bad, n) else "ok"; wrong += r != want
    print("%-7s %-7s wanted %-6s %s%s" % ("as said" if r == want else "WRONG", r, want, n, " | " + why[i] if i in why else ""))
fails = sum(r == "FAILED" for r in got.values())
print("%d tests, wanted %d. %d failed. %d not as said" % (len(got), count, fails, wrong))
sys.exit(0 if len(got) == count and not wrong and bool(bad) == bool(fails) else 1)
