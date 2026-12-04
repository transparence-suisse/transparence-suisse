#!/bin/zsh
# Backup of the local raw cache (harvest/db). Parts of it cannot be fetched again: old register states,
# archived snapshots and pages that have since changed or gone. Keep at least one copy on a different disk.
#
#   release/backup_cache.sh <destination folder>     e.g. /Volumes/BackupDisk/transparence-suisse
#
# Writes harvest-db-<date>.tar.gz and a .sha256 next to it, then checks the copy: the archive lists exactly
# the files of the cache, the checksum matches and the SQLite database in it passes integrity_check.
# The database is copied with SQLite's online backup, so a consistent copy is taken even while it is open.
# The finished files are made read-only. An existing backup of the same day is never overwritten.
# The cache holds raw source pages; the archive is private like the cache and never goes into a repository.
set -euo pipefail
(( $# == 1 )) || { echo "usage: $0 <destination folder>"; exit 2; }
ROOT=$(git rev-parse --show-toplevel)
SRC=$(cd "$ROOT/harvest/db" && pwd -P)
DEST=$(mkdir -p "$1" && cd "$1" && pwd -P)
case "$DEST/" in "$ROOT"/*|"$SRC"/*) echo "the destination must be outside the repository and the cache"; exit 2;; esac
OUT=$DEST/harvest-db-$(date -u +%Y-%m-%d).tar.gz
[[ ! -e $OUT ]] || { echo "$OUT exists already; not overwritten"; exit 1; }
TMP=$(mktemp -d)
trap 'rm -rf "$TMP" "$OUT.part" "$OUT.tar"' EXIT

DB=swisslobby.sqlite
sqlite3 "$SRC/$DB" ".backup '$TMP/$DB'"
[[ $(sqlite3 "$TMP/$DB" 'PRAGMA integrity_check;') == ok ]] || { echo "database copy failed integrity_check"; exit 1; }

(cd "$SRC" && find . -type f ! -name "$DB" ! -name "$DB-wal" ! -name "$DB-shm" | LC_ALL=C sort) > "$TMP/files"
# bsdtar applies a later -C to a -T list as well, so the cache and the database copy go in separately
tar -cf "$OUT.tar" -C "$SRC" -T "$TMP/files"
tar -rf "$OUT.tar" -C "$TMP" "$DB"
gzip -c "$OUT.tar" > "$OUT.part"
rm -f "$OUT.tar"

# check the archive before it counts as a backup
tar -tzf "$OUT.part" | sed 's|^\./||' | LC_ALL=C sort > "$TMP/listed"
{ sed 's|^\./||' "$TMP/files"; echo "$DB"; } | LC_ALL=C sort > "$TMP/expected"
cmp -s "$TMP/listed" "$TMP/expected" || { echo "archive file list differs from the cache"; exit 1; }
mkdir "$TMP/check"
tar -xzf "$OUT.part" -C "$TMP/check" "$DB"
[[ $(sqlite3 "$TMP/check/$DB" 'PRAGMA integrity_check;') == ok ]] || { echo "database in the archive is damaged"; exit 1; }

mv "$OUT.part" "$OUT"
(cd "$DEST" && shasum -a 256 "${OUT:t}" > "${OUT:t}.sha256" && shasum -a 256 -c "${OUT:t}.sha256" >/dev/null)
chmod a-w "$OUT" "$OUT.sha256"
echo "$OUT: $(wc -l < "$TMP/expected" | tr -d ' ') files, $(du -h "$OUT" | cut -f1)"
echo "Copy it to a second disk as well; a backup on the same disk does not survive a disk failure."
