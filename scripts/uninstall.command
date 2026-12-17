#!/bin/sh
set -eu
export PATH="$PATH:/opt/homebrew/bin:/usr/local/bin:$HOME/.local/bin"
if ! command -v python3 >/dev/null 2>&1; then
  echo "Install Python 3.10 or later, then retry." >&2
  exit 1
fi
dir=$(CDPATH='' cd -P "$(dirname "$0")" && pwd)
op=$(basename "$0" .command)
exec python3 -I -B "$dir/manage.py" "$op" "$@"
