#!/bin/zsh
# Publish the current HEAD of the working repository to the public repository.
#
#   release/publish_public.sh <public-clone> "commit message"
#
# The public repository has its own history: only the tree of HEAD is copied, never the working
# repository's history. Gitleaks scans the copy before anything is pushed; the push goes to main, where
# CI and the Pages deploy run. Requires a clean working tree. Deleted, skipped or weakened tests stop the
# publish until a person has looked at them (release/st_release/test_guard.py).
set -euo pipefail
SRC=$(git rev-parse --show-toplevel)
DST=${1:?public clone}
MSG=${2:?commit message}
[[ -z $(git -C "$SRC" status --porcelain) ]] || { echo "working tree not clean"; exit 1; }
git -C "$DST" pull --ff-only -q
TMP=$(mktemp -d)
git -C "$SRC" archive HEAD | tar -x -C "$TMP"
rsync -a --delete --exclude .git "$TMP"/ "$DST"/
rm -rf "$TMP"
cd "$DST"
git add -A
if git diff --cached --quiet; then echo "nothing to publish"; exit 0; fi
git diff --cached --stat | tail -1
python3 "$SRC/release/st_release/test_guard.py" --repo . --cached || [[ ${TESTS_REVIEWED:-} == 1 ]] || {
  echo "review the test changes above, then publish again with TESTS_REVIEWED=1"; git reset -q; exit 1; }
gitleaks dir . --no-banner --config .gitleaks.toml || { echo "gitleaks found something: nothing pushed"; git reset -q; exit 1; }
git -c user.name="Transparence Suisse" -c user.email="noreply@transparence-suisse.invalid" commit -qm "$MSG"
git push -q origin main
echo "published $(git rev-parse --short HEAD)"
