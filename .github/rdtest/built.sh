# TEST ONLY. built.sh <build workflow> <commit> <artifact>: waits for the build of exactly this commit and hands on its run and the SHA-256.
# An empty answer or an error of GitHub is not a result: it asks again
set -u; W=$1; S=$2; A=$3; r=""
for i in $(seq "${MINUTES:-10}"); do
  r=$(gh api "repos/$GITHUB_REPOSITORY/actions/workflows/$W/runs?head_sha=$S&per_page=1" --jq '.workflow_runs[0] | select(. != null) | "\(.id) \(.status) \(.conclusion)"' 2>/dev/null) || r=""
  echo "$(date -u +%T) build of ${S:0:7}: ${r:-not there yet}"
  case "$r" in *" completed success") break;; *" completed "*) echo "NO TEST WAS RUN: the build of this commit failed"; exit 1;; esac
  sleep 60
done
case "$r" in *" completed success");; *) echo "NO TEST WAS RUN: no finished build of this commit"; exit 1;; esac
gh run download "${r%% *}" -R "$GITHUB_REPOSITORY" -n "$A" -D built || exit 1
sha256sum built/* ; sha256sum built/*.exe built/*.apk 2>/dev/null | cut -c1-64 | sort -u > sums; test "$(wc -l < sums)" = 1 || { echo "not one and the same file"; exit 1; }
echo "run=${r%% *}" >> "$GITHUB_OUTPUT"; echo "file=$(cat sums)" >> "$GITHUB_OUTPUT"
