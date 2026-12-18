#!/bin/zsh
# Monthly data refresh: fetch, check, test, commit, build. Publishing stays a separate, human step.
#
#   release/refresh.sh            full refresh (network; the harvest phase can take hours)
#   release/refresh.sh --no-fetch re-derive and check from the data already on disk
#   release/refresh.sh --resume   after a stopped run and a reviewed fix: keep today's downloads, rerun from step 2
#
# Run it from the working repository on the machine that holds the local cache (harvest/db).
# Each step stops the run on failure. Nothing is committed before every check has passed, and nothing is
# published: read the notes the guard prints, then publish with
#   release/publish_public.sh ~/transparence-suisse "Data refresh <date>"
#
# Undo a stopped refresh with: git checkout -- harvest/public measures/st_measures/data
set -euo pipefail
ROOT=$(git rev-parse --show-toplevel)
cd "$ROOT"
MODE=${1:-}
# --resume continues on the downloads of a stopped run, so only the data folders may differ from the last commit
if [[ $MODE == --resume ]]; then
  [[ -z $(git status --porcelain | grep -vE '^( M|\?\?) harvest/public/(data|feeds)/|^ M docs/gaps/|^ M measures/st_measures/data/') ]] || {
    echo "--resume: commit the reviewed fix first; only data folders may be uncommitted"; git status --porcelain | grep -vE 'harvest/public/(data|feeds)/|docs/gaps/|measures/st_measures/data/'; exit 1; }
else
  [[ -z $(git status --porcelain) ]] || { echo "working tree not clean: commit or stash first"; exit 1; }
fi
PY=${PY:-$ROOT/core/.venv/bin/python}
export PYTHONPATH=$ROOT/release:$ROOT/rules:$ROOT/measures
STAMP=$(date -u +%Y-%m-%d)
mkdir -p build
LOG=$ROOT/build/refresh-$STAMP.log
: > "$LOG"
step() { print -P "%B$1%b"; }
run() { "$@" >>"$LOG" 2>&1 || { echo "  failed: $* (log: $LOG)"; tail -15 "$LOG"; exit 1; }; }

if [[ $MODE == --resume ]]; then
  step "1/7 resume: keep the downloads on disk, re-derive"
  (cd harvest && run node scripts/build_all.mjs)
elif [[ $MODE != --no-fetch ]]; then
  step "1/7 harvest and derive (network)"
  # build_local_data.mjs is the Parliament dump (members, committees, mandates, votes): an opt-in export in
  # build_all, so it runs here first; without it the member list stays at its last download
  (cd harvest && run node scripts/build_local_data.mjs && run node scripts/build_all.mjs --harvest)
else
  step "1/7 derive only (no network)"
  (cd harvest && run node scripts/build_all.mjs)
fi
(cd harvest && run node scripts/build_datapackage.mjs)
# the download date of every rewritten file (shown per source in the datasheet; required by the Parliament's terms)
if [[ $MODE == --no-fetch ]]; then run "$PY" -m st_release.retrieved --update --note "rebuilt from earlier downloads"
else run "$PY" -m st_release.retrieved --update; fi

step "2/7 guard against data loss, table schemas"
"$PY" -m st_release.refresh_guard --repo "$ROOT" || {
  echo "  stopped: a source lost data. Nothing committed. Undo: git checkout -- harvest/public/data"; exit 1; }
"$PY" -m st_release.schema_check --root "$ROOT" || {
  echo "  stopped: a harvest file no longer matches its table schema (release/st_release/schemas.json)."
  echo "  A changed source format needs a reviewed schema change. Nothing committed. Undo: git checkout -- harvest/public/data"; exit 1; }

step "3/7 lead snapshot and measures"
run "$PY" -m st_measures.lead_extracts
run "$PY" -m st_adapters.cli --out "$ROOT/build/ledger.json"
run "$PY" -m st_measures.cli

step "4/7 publication rules, accuracy of every record"
run "$PY" -m st_rules check --root "$ROOT" --ledger "$ROOT/build/ledger.json"
# every ledger record with a checker against the file it cites (a few minutes); stops on any mismatch
run "$PY" -m st_release.accuracy --ledger "$ROOT/build/ledger.json" --all --strict --out "$ROOT/build/ACCURACY_FULL.md"

step "5/7 tests"
# one pytest run per suite, as in CI: the suites share test file names (test_simap.py ...)
(cd core && run "$PY" -m pytest packages services apps -q)
for suite in adapters/tests rules/tests measures/tests release/tests; do run "$PY" -m pytest "$suite" -q; done
(cd harvest && run npx vitest run)

if [[ -z $(git status --porcelain) ]]; then
  echo "no data changed; nothing to commit or build"; exit 0
fi
step "6/7 commit"
git add -A harvest/public/data harvest/public/feeds measures/st_measures/data docs/gaps harvest/README.md
git status --porcelain | grep -v '^[AMDR] ' && { echo "  stopped: files outside the data folders changed (listed above)"; exit 1; }
git commit -qm "Data refresh $STAMP"

step "7/7 release bundle and site"
run "$PY" site/build.py --rebuild-bundle --release
run "$PY" -m pytest site/tests -q
grep -E "^i18n" "$LOG" | tail -2
echo "done. Missing translations (if any): site/i18n/extract.py --lang fr --json /tmp/missing_fr.json"
echo "publish: release/publish_public.sh ~/transparence-suisse \"Data refresh $STAMP\""
