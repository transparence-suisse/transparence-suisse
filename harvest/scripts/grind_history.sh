#!/bin/bash
# Unattended multi-window historical vote load (see build_sqlite.mjs).
# Runs the session-banking loader; if the API quota cuts a run short, sleeps
# COOLDOWN and probes again. The loader starts at a small page size, so each
# probe costs ~60KB — failed probes are nearly free, open windows are caught
# within minutes of opening. Exits when the load completes (loader clears its
# own resume state on clean completion) or after MAX_CYCLES probes.
set -u
cd "$(dirname "$0")/.."
NODE="${NODE_BIN:-$HOME/.nvm/versions/node/v22.19.0/bin/node}"
MAX_CYCLES="${MAX_CYCLES:-96}"
COOLDOWN="${COOLDOWN:-1800}"    # 30min probe rhythm
DELAY="${DELAY:-150}"           # ms between requests: quota is volume-based, so
                                # moderate speed just reaches the cap sooner

for ((i = 1; i <= MAX_CYCLES; i++)); do
  echo "=== grind cycle $i/$MAX_CYCLES · $(date '+%F %T') ==="
  "$NODE" scripts/build_sqlite.mjs --resume --delay "$DELAY"

  # Loader drops stage_done_sessions only on CLEAN completion.
  DONE=$("$NODE" -e "
    const D=require('better-sqlite3');
    const db=new D('db/swisslobby.sqlite',{readonly:true});
    const t=db.prepare(\"SELECT name FROM sqlite_master WHERE name='stage_done_sessions'\").get();
    console.log(t ? 'no' : 'yes'); db.close();")
  if [ "$DONE" = "yes" ]; then
    echo "=== HISTORY COMPLETE after $i cycle(s) · $(date '+%F %T') ==="
    exit 0
  fi
  echo "=== window exhausted; cooling down ${COOLDOWN}s ==="
  sleep "$COOLDOWN"
done
echo "=== MAX_CYCLES reached without completion — relaunch to continue ==="
exit 2
