"""only_text.py <folder>: stops the job, and with it the upload, if anything but short texts lies in the folder,
or if no licence text was found."""
import os, re, sys
total, licence = 0, []
for n in sorted(os.listdir(sys.argv[1])):
    b = open(os.path.join(sys.argv[1], n), "rb").read(); total += len(b)
    t = b.decode("utf-16", "replace") if b[:2] in (b"\xff\xfe", b"\xfe\xff") else b.decode("latin1")
    assert re.search(r"\.(rtf|txt|html?)$", n, re.I) and (t.startswith("{\\rtf") or "\0" not in t), "not a text: " + n
    if re.search(r"licen[sc]e|eula", n, re.I): licence.append((n, bool(re.search("evaluation", t, re.I))))
    print(len(b), n)
assert total < 20_000_000, "too much for a text"
print("licence files: %d, of them speak of an evaluation: %s" % (len(licence), [n for n, e in licence if e]))
assert licence, "no licence text found"
