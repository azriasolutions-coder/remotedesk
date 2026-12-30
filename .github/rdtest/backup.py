"""Does the phone's backup, or the move to a new phone, take our files (RD-12)?
backup.py <source folder>   reads the manifest and the rules in the source."""
import re, sys, xml.etree.ElementTree as E
A = "{http://schemas.android.com/apk/res/android}"; M = sys.argv[1] + "/flutter/android/app/src/main/"
# Android reads each of these places by itself: leaving out "root" does not leave out "file"
PLACES = {"root", "file", "database", "sharedpref", "external", "device_root", "device_file", "device_database", "device_sharedpref"}
app = E.parse(M + "AndroidManifest.xml").getroot().find("application"); bad = 0
def line(ok, text):
    global bad; bad += not ok; print("%-4s %s" % ("ok" if ok else "BAD", text))
def left_out(node): return {e.get("domain") for e in node.findall("exclude") if e.get("path") == "."} if node is not None and not node.findall("include") else set()
def rules(attr):
    m = re.fullmatch(r"@xml/(\w+)", app.get(A + attr) or "")
    try: return E.parse(M + "res/xml/%s.xml" % m[1]).getroot() if m else None
    except OSError: return None
line(app.get(A + "allowBackup") == "false", "backup is switched off (allowBackup=%s, the default is on)" % app.get(A + "allowBackup"))
new, old = rules("dataExtractionRules"), rules("fullBackupContent")
for name in ("cloud-backup", "device-transfer"):  # Android 12 and later. Moving to a new phone ignores allowBackup
    miss = PLACES - left_out(new.find(name) if new is not None else None); line(not miss, "Android 12+, %s: %s" % (name, "nothing leaves" if not miss else "leaves: " + ", ".join(sorted(miss))))
miss = {p for p in PLACES if not p.startswith("device_")} - left_out(old); line(not miss, "Android 7 to 11: %s" % ("nothing leaves" if not miss else "leaves: " + ", ".join(sorted(miss))))
print("%d of 4 bad" % bad); sys.exit(1 if bad else 0)
