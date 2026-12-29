#!/usr/bin/env python3
"""RemoteDesk: Windows packaging helpers used by .github/workflows/remotedesk-windows.yml.

  brand_windows.py plugin   after `flutter pub get`: give the multi window plugin our file details,
                            our icon and our window class name (upstream ships its own there)
  brand_windows.py scan DIR...   print the version details of every exe and dll and fail on an
                            upstream name. The legal credit in LegalCopyright is the one exception.
"""
import json
import pathlib
import re
import shutil
import subprocess
import sys
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[2]
FORBIDDEN = re.compile(r"rustdesk|carriez|purslane|flutter_hbb", re.I)
CREDIT = "Copyright (C) 2026 AzriaSolutions. Portions (C) Purslane Tech Pte. Ltd. AGPL-3.0."


def replace(path, pairs):
    text = path.read_bytes().decode("utf-8")
    for old, new in pairs:
        if text.count(old) < 1:
            sys.exit("not found in %s: %s" % (path.name, old))
        text = text.replace(old, new)
    path.write_bytes(text.encode("utf-8"))


def plugin():
    config = ROOT / "flutter/.dart_tool/package_config.json"
    packages = json.loads(config.read_text(encoding="utf-8"))["packages"]
    uri = next(p["rootUri"] for p in packages if p["name"] == "desktop_multi_window")
    url = urllib.parse.urlparse(uri)
    base = pathlib.Path(urllib.request.url2pathname(url.path)) if url.scheme else (config.parent / uri)
    win = base.resolve() / "windows"
    replace(win / "icon.rc", [
        ('"Copyright (C) 2022 com.carriez. All rights reserved."', '"%s"' % CREDIT),
        ('"com.carriez"', '"AzriaSolutions"'),
        ('"flutter_hbb.exe"', '"desktop_multi_window_plugin.dll"'),
        ('"flutter_hbb"', '"RemoteDesk"'),
    ])
    replace(win / "flutter_window.cc", [("RustdeskMultiWindow", "RemoteDeskMultiWindow")])
    shutil.copyfile(ROOT / "flutter/windows/runner/resources/app_icon.ico", win / "resources/app_icon.ico")
    print("plugin branded:", win)


def scan(dirs):
    script = (
        "[Console]::OutputEncoding=[Text.Encoding]::UTF8;"
        "Get-ChildItem -Recurse -File -Include *.exe,*.dll -Path %s | %% { $v=$_.VersionInfo;"
        "[pscustomobject]@{File=$_.Name;Path=$_.FullName;ProductName=$v.ProductName;CompanyName=$v.CompanyName;"
        "FileDescription=$v.FileDescription;InternalName=$v.InternalName;OriginalFilename=$v.OriginalFilename;"
        "LegalCopyright=$v.LegalCopyright;LegalTrademarks=$v.LegalTrademarks;Comments=$v.Comments} }"
        " | ConvertTo-Json -Compress"
    ) % ",".join("'%s'" % d for d in dirs)
    out = subprocess.run(["powershell", "-NoProfile", "-Command", script], capture_output=True, check=True).stdout
    items = json.loads(out.decode("utf-8"))
    items = items if isinstance(items, list) else [items]
    bad = []
    for item in items:
        path = item.pop("Path")
        details = {k: (v or "").strip() for k, v in item.items() if (v or "").strip()}
        print(json.dumps(details, ensure_ascii=False))
        for key, value in details.items():
            if FORBIDDEN.search(value) and not (key == "LegalCopyright" and value == CREDIT):
                bad.append("%s: %s = %s" % (path, key, value))
    print("%d files checked, %d with an upstream name" % (len(items), len(bad)))
    if bad or not items:
        sys.exit("\n".join(bad) or "no files found")


if __name__ == "__main__":
    plugin() if sys.argv[1] == "plugin" else scan(sys.argv[2:])
