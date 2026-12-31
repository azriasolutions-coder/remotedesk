# TEST ONLY. Waits until the run "TEST installer" of this commit is over, whatever its result. The account has about 20 computers at a time:
# with more, one of a pair would wait in the queue while the other one runs out of time
set -u; s=""
for i in $(seq "${MINUTES:-300}"); do
  s=$(gh api "repos/$GITHUB_REPOSITORY/actions/workflows/rdtest.yml/runs?head_sha=$GITHUB_SHA&per_page=1" --jq '.workflow_runs[0] | select(. != null) | "\(.status) \(.conclusion)"' 2>/dev/null) || s=""
  [ $((i % 10)) = 1 ] && echo "$(date -u +%T) the other tests: ${s:-not listed yet}"
  case "$s" in "completed "*) echo "$(date -u +%T) over: $s"; exit 0;; esac
  sleep 60
done
echo "the other tests are still not over"; exit 1
