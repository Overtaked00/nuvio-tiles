#!/bin/zsh
# Hourly (while the Mac is awake): listen to Live TV links from the home connection (the streaming sites block
# GitHub's machines) and publish live/linklang.json to the live-data branch, where the guide job picks it up.
set -e
export PATH=/opt/homebrew/bin:/usr/bin:/bin:$PATH
cd ~/ideas/nuvio
LOG=~/Library/Logs/iguani-linklang.log
{
  echo "== $(date)"
  # skip if the guide job is mid-run (it republishes live-data)
  if gh run list -R Overtaked00/nuvio-tiles -w update-live-guide.yml -L 1 --json status -q '.[0].status' | grep -q in_progress; then echo "guide job running, skip"; exit 0; fi
  git fetch -q origin live-data
  git show origin/live-data:linklang.json > live/linklang.json 2>/dev/null || true
  git show origin/live-data:channels.json > /tmp/iguani-channels.json 2>/dev/null && export IGUANI_CHANNELS=/tmp/iguani-channels.json || true
  python3 live/linklang.py 120
  W=$(mktemp -d); git worktree add -q "$W" origin/live-data
  cp live/linklang.json "$W/linklang.json"
  cd "$W" && git add linklang.json && (git commit -qm "linklang from home $(date -u +%FT%TZ)" && git push -q origin HEAD:live-data || true)
  cd ~/ideas/nuvio && git worktree remove --force "$W"
} >> $LOG 2>&1
