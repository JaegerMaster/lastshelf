#!/usr/bin/env bash
# Readarr/Sonarr/Radarr -> The Last Shelf request hook.
# Settings -> Connect -> Custom Script. Set these two env vars (Readarr passes them through),
# or edit the defaults below:
#   LASTSHELF_HOOK_URL    e.g. http://HOST:8766/get
#   LASTSHELF_HOOK_TOKEN  the HOOK_TOKEN from hook.env
set -euo pipefail
URL="${LASTSHELF_HOOK_URL:-http://127.0.0.1:8766/get}"
TOKEN="${LASTSHELF_HOOK_TOKEN:-change-me}"

ev="${readarr_eventtype:-${sonarr_eventtype:-${radarr_eventtype:-}}}"
[ "$ev" = "Test" ] && exit 0            # connection test: succeed, do nothing

title="${readarr_book_title:-${readarr_addedbook_title:-${sonarr_series_title:-${radarr_movie_title:-}}}}"
author="${readarr_author_name:-${readarr_addedauthor_name:-}}"
[ -n "${title}" ] || exit 0

# send as query params (no JSON escaping needed)
curl -fsS -G "$URL" \
  -H "X-Api-Key: $TOKEN" \
  --data-urlencode "title=$title" \
  ${author:+--data-urlencode "author=$author"} >/dev/null || true
