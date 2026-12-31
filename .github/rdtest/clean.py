# TEST ONLY. clean.py <folder> ... runs before every upload: each secret of this run is searched for in these folders, and if one is there nothing is uploaded.
# The ID is no secret, but it is not needed in the evidence either: it is taken out of the text files. What a picture shows cannot be searched
import glob, json, os, sys, tempfile
from common import unseal
TEXT = (".txt", ".json", ".jsonl", ".log", ".xml", ".html", ".yml")
def secrets_of_this_run():
    # a file that is there and cannot be read ends this program with an error, and then nothing is uploaded either
    d = json.load(open("creds.json", encoding="utf8")) if os.path.exists("creds.json") else {}
    for p in glob.glob("creds/*") if os.path.exists("priv.key") else []: d.update(unseal(os.path.basename(p)))
    return d
def forms(v): return v.encode("utf8"), v.encode("utf-16-le"), v.encode("utf-16-be")
def files(folders): return [p for f in folders for p in glob.glob(f + "/**/*", recursive=True) if os.path.isfile(p)]
def search(folders, d): return [(p, k) for p in files(folders) for b in [open(p, "rb").read()] for k, v in d.items() if k != "id" and any(x in b for x in forms(v))]
def without_id(folders, i):
    n = 0
    for p in files(folders):
        b = open(p, "rb").read()
        if p.lower().endswith(TEXT) and i.encode() in b: open(p, "wb").write(b.replace(i.encode(), b"<id>")); n += 1
    return n
def control(d):
    # planted in a folder of its own, each secret has to be found in both ways a program may write it
    with tempfile.TemporaryDirectory() as t:
        for k, v in d.items(): [open("%s/%s-%d.bin" % (t, k, n), "wb").write(b"before" + x + b"after") for n, x in enumerate(forms(v))]
        return len(search([t], d)) == 3 * len([k for k in d if k != "id"])
if __name__ == "__main__":
    d = secrets_of_this_run()
    if not d: print("no secret was made in this run yet, nothing to search for"); sys.exit(0)
    if not control(d): print("the search does not find what was planted: nothing is uploaded"); sys.exit(2)
    found = search(sys.argv[1:], d); n = without_id(sys.argv[1:], d["id"]) if d.get("id") else 0
    print("%d files searched for %s. The ID was taken out of %d of them" % (len(files(sys.argv[1:])), sorted(k for k in d if k != "id"), n))
    for p, k in found: print("SECRET in", p, "| which one:", k)
    sys.exit(1 if found else 0)
