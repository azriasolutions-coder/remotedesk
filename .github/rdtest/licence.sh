#!/usr/bin/env bash
# TEST ONLY. Measures the machine, fetches Microsoft's evaluation image, takes out the licence text and nothing else.
# Installs no Windows, starts no virtual machine, keeps no part of the image.
set -euo pipefail
NAME=$1; URL=$2; OUT=$PWD/out/$NAME; W=$PWD/work; mkdir -p "$OUT" "$W"
free_gb() { df --output=avail -BG / | tail -1 | tr -dc 0-9; }
names() { 7z l -slt "$1" | sed -n 's/^Path = //p' | tail -n +2; }
{
  echo "== machine, as GitHub gives it"; nproc; grep -m1 "model name" /proc/cpuinfo; free -m; df -h / /mnt || df -h /
  echo "== virtualisation"; ls -l /dev/kvm; grep -oE -m1 'vmx|svm' /proc/cpuinfo | head -1; cat /sys/module/kvm_*/parameters/nested
  sudo python3 -c "import fcntl; f = open('/dev/kvm', 'rb+', buffering=0); print('KVM answers, version', fcntl.ioctl(f, 0xAE00))"
  echo "== what a guest would need, only asked for, not installed"
  sudo apt-get -qq update; apt-get install -s qemu-system-x86 ovmf swtpm | tail -1 || true
} 2>&1 | tee "$OUT/machine.txt"
sudo apt-get install -y -qq wimtools p7zip-full > /dev/null

# the image itself, the Windows file inside it, and a little room
SIZE=$(curl -sSIL "$URL" | tr -d '\r' | awk 'tolower($1) == "content-length:" {n = $2} END {print n}'); NEED=$(( SIZE * 2 / 1000000000 + 2 ))
echo "free: $(free_gb) GB, needed for the image: $NEED GB" | tee -a "$OUT/machine.txt"
if [ "$(free_gb)" -lt "$NEED" ]; then
  sudo rm -rf /usr/local/lib/android /usr/share/dotnet
  echo "too small, so the Android and dotnet folders of this machine were removed. free now: $(free_gb) GB" | tee -a "$OUT/machine.txt"
fi
{
  echo "== download"; date -u +%T
  curl -sSL --fail -o "$W/w.iso" -w 'from %{url_effective}\n%{size_download} bytes in %{time_total} s, %{speed_download} bytes a second\n' "$URL"
  sha256sum "$W/w.iso" | cut -c1-64; echo "free with the image: $(free_gb) GB"
} 2>&1 | tee "$OUT/download.txt"

# licence files that lie open on the disc
names "$W/w.iso" > "$W/all.txt"; T=$(date +%s)
grep -iE '(licen[sc]e|eula)[^/]*\.(rtf|txt|html?)$' "$W/all.txt" > "$W/open.txt" || true
while read -r f; do 7z e -so "$W/w.iso" "$f" > "$OUT/disc-$(tr '/ ' '--' <<< "$f")" < /dev/null; done < "$W/open.txt"
# and those inside the Windows image
F=$(grep -iE '^sources/install\.(wim|esd)$' "$W/all.txt" | head -1); test -n "$F"
7z e -y -o"$W" "$W/w.iso" "$F" > /dev/null; rm "$W/w.iso"; IMAGE=$W/$(basename "$F")
wiminfo "$IMAGE" | grep -E '^(Index|Name|Description|Edition ID|Build|Service Pack Build|Architecture|Languages|Default Language|Total Bytes)' | tee "$OUT/edition.txt"
wimdir "$IMAGE" 1 > "$W/inside-all.txt"
grep -iE '/(licen[sc]e|eula)[^/]*\.(rtf|txt|html?)$' "$W/inside-all.txt" | grep -viE 'openssh|winsxs' > "$W/inside.txt" || true
while read -r f; do wimextract "$IMAGE" 1 "$f" --to-stdout > "$OUT/windows$(tr '/ ' '--' <<< "$f")" < /dev/null; done < "$W/inside.txt"
rm -r "$W"; echo "taken out in $(( $(date +%s) - T )) s" | tee -a "$OUT/download.txt"

# only text may leave this machine
python3 "$(dirname "$0")/only_text.py" "$OUT"
